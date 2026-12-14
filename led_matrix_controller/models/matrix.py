"""Constants and class for managing the RGB LED Matrix."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass, field
from heapq import heapify
from itertools import count
from json import dumps
from math import isfinite
from os import getpid, kill
from queue import Empty, PriorityQueue
from signal import SIGTERM
from threading import Condition, RLock, Thread
from time import monotonic, time
from typing import (
    TYPE_CHECKING,
    Any,
    ClassVar,
    Final,
    NotRequired,
    TypedDict,
    cast,
)

import numpy as np
from content import Clock, Combination
from content.base import (
    ContentBase,
    GridView,
    PreDefinedContent,
    StopType,
)
from content.dynamic_content import DynamicContent
from content.setting import Setting, TransitionableParameterSetting
from PIL import Image
from utils import const, mtrx
from utils.helpers import to_kebab_case
from utils.tracing import frame_trace
from wg_utilities.decorators import process_exception
from wg_utilities.loggers import get_streaming_logger

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from numpy.typing import DTypeLike, NDArray
    from opentelemetry.trace import Span, Tracer
    from utils.mqtt import MqttClient

    from .led_matrix_options import LedMatrixOptions

LOGGER = get_streaming_logger(__name__)

# The native fast path reads a private Pillow pointer. Both drivers accept this flag positionally.
_USE_UNSAFE_PILLOW_POINTER: Final = False


ContentParameters = dict[str, str]


def _is_requested(content: ContentBase[GridView] | ContentBase[mtrx.Canvas]) -> bool:
    """Whether content still has an outstanding display request."""
    return (
        content.priority != const.MAX_PRIORITY
        and isfinite(content.priority)
        and content.stop_reason not in {StopType.CANCEL, StopType.EXPIRED}
    )


class ContentPayload(TypedDict):
    """Object sent via MQTT to display content on the matrix."""

    id: str
    priority: float | None
    parameters: NotRequired[ContentParameters]


class Dimensions(TypedDict):
    """Dimensions of the matrix."""

    height: int
    width: int


class ContentQueue:
    """Thread-safe queue with stable priorities and FIFO ordering for ties."""

    class MqttMeta(TypedDict):
        """Metadata for MQTT messages."""

        id: str
        parameters: ContentParameters

    def __init__(self, mqtt_client: MqttClient, topic_root: str) -> None:
        self._queue: PriorityQueue[
            tuple[
                float,
                int,
                ContentBase[GridView] | ContentBase[mtrx.Canvas],
                ContentParameters,
            ]
        ] = PriorityQueue()
        self._sequence = count()
        self.mqtt_client = mqtt_client
        self.state_topic = f"/{topic_root.strip('/')}/state"
        self.attrs_topic = f"/{topic_root.strip('/')}/attributes"
        self.mqtt_client.add_topic_callback(self.attrs_topic, self.validate_queue_content)

    def get(
        self,
        block: bool = True,  # ruff:ignore[boolean-type-hint-positional-argument, boolean-default-value-positional-argument]
        timeout: float | None = None,
        *,
        pop: bool = True,
    ) -> tuple[
        float,
        ContentBase[GridView] | ContentBase[mtrx.Canvas],
        ContentParameters,
    ]:
        """Select the next item using the priority captured when it was queued."""
        if pop:
            priority, _, content, parameters = self._queue.get(block, timeout)
            content.priority = priority
            self.send_mqtt_messages()
        else:
            with self._queue.mutex:
                if not self._queue.queue:
                    raise Empty

                priority, _, content, parameters = self._queue.queue[0]

        return priority, content, parameters

    def add(
        self,
        content: ContentBase[GridView] | ContentBase[mtrx.Canvas],
        parameters: ContentParameters,
    ) -> None:
        """Queue a content instance once, replacing an earlier request for it."""
        if content.priority == const.MAX_PRIORITY or not isfinite(content.priority):
            LOGGER.warning(
                "Content %s has invalid priority %s",
                content.id,
                content.priority,
            )
            return

        with self._queue.mutex:
            self._queue.queue[:] = [
                entry for entry in self._queue.queue if entry[2] is not content
            ]
            self._queue.queue.append(
                (round(content.priority, 3), next(self._sequence), content, parameters),
            )
            heapify(self._queue.queue)
            self._queue.not_empty.notify()

        self.send_mqtt_messages()

    def remove(
        self,
        content: ContentBase[GridView] | ContentBase[mtrx.Canvas],
        parameters: ContentParameters,
    ) -> None:
        """Remove a request and restore heap ordering atomically."""
        with self._queue.mutex:
            self._queue.queue[:] = [
                entry
                for entry in self._queue.queue
                if not (entry[2] is content and entry[3] == parameters)
            ]
            heapify(self._queue.queue)

        self.send_mqtt_messages()

    def empty(self) -> bool:
        """Whether there is any queued content."""
        return self._queue.empty()

    def qsize(self) -> int:
        """Number of queued requests."""
        return self._queue.qsize()

    def send_mqtt_messages(self) -> None:
        """Publish a consistent queue snapshot, including tied priorities."""
        attrs = self.mqtt_attributes
        self.mqtt_client.publish(
            topic=self.attrs_topic,
            payload=dumps(attrs),
            retain=True,
        )
        self.mqtt_client.publish(topic=self.state_topic, payload=len(attrs), retain=True)

    def validate_queue_content(self, payload: dict[str, MqttMeta]) -> None:
        """Ensure the retained MQTT messages match the queue."""
        if payload != self.mqtt_attributes:
            self.send_mqtt_messages()

    def __contains__(
        self,
        content_tuple: tuple[ContentBase[Any], ContentParameters],
    ) -> bool:
        """Check if the queue contains the content."""
        return any(c is content_tuple[0] and p == content_tuple[1] for _, c, p in self)

    def __iter__(
        self,
    ) -> Iterator[
        tuple[float, ContentBase[GridView] | ContentBase[mtrx.Canvas], ContentParameters]
    ]:
        """Iterate over an ordered snapshot rather than the live heap."""
        with self._queue.mutex:
            snapshot = sorted(self._queue.queue)

        return iter(
            (priority, content, parameters)
            for priority, _, content, parameters in snapshot
        )

    @property
    def mqtt_attributes(self) -> dict[str, MqttMeta]:
        """MQTT attributes with stable queued priorities and unique keys for ties."""
        attributes: dict[str, ContentQueue.MqttMeta] = {}
        for priority, content, parameters in self:
            key = f"{priority:.3f}"
            suffix = 2
            while key in attributes:
                key = f"{priority:.3f}:{suffix}"
                suffix += 1

            attributes[key] = {"id": content.id, "parameters": parameters}

        return attributes


@dataclass(frozen=True, slots=True)
class _DisplayedFrame:
    """Snapshot of the pixels encoded in the visible native canvas."""

    canvas: mtrx.Canvas = field(compare=False)
    pixels: bytes
    brightness: int
    clock: tuple[int, int, int, tuple[int, ...], bytes] | None


class Matrix:
    """Class for displaying track information on an RGB LED Matrix."""

    COMBINATION_OVERRIDES: ClassVar[dict[tuple[str, ...], tuple[str, ...]]] = {
        ("clock", "now-playing"): ("now-playing", "clock"),
    }
    """Overrides for content combination ordering.

    Key is combination, sorted alphabetically.
    Value is the combination's content in the desired order, from back to front.
    """

    OPTIONS: ClassVar[LedMatrixOptions] = {
        "cols": const.MATRIX_HEIGHT,
        "rows": const.MATRIX_WIDTH,
        "brightness": 100,
        "gpio_slowdown": 4,
        "hardware_mapping": "adafruit-hat-pwm",
        "show_refresh_rate": const.DEBUG_MODE,
        "limit_refresh_rate_hz": const.TICKS_PER_SECOND,
        "pwm_lsb_nanoseconds": 80,
        # "pwm_dither_bits": 1,  # ruff:ignore[commented-out-code]
    }

    PROGRESS_PUBLISH_INTERVAL: ClassVar[float] = 5.0

    canvas: mtrx.Canvas
    tick_condition: Condition

    id: Final = "matrix"

    def __init__(
        self,
        *,
        mqtt_client: MqttClient,
        content_works_with: dict[type[ContentBase[Any]], set[type[ContentBase[Any]]]],
        options: LedMatrixOptions = OPTIONS,
        tracer: Tracer | None = None,
    ) -> None:
        self.mqtt_client = mqtt_client
        self._tracer = tracer
        self._next_frame_trace = 0.0
        self.content_works_with = content_works_with

        brightness_setting = TransitionableParameterSetting(
            minimum=0,
            maximum=100,
            transition_rate=0.1,
            fp_precision=0,
            icon="mdi:brightness-percent",
            unit_of_measurement="%",
        ).setup(
            field_name="brightness",
            instance=self,
            type_=int,
        )
        brightness_setting.matrix = self
        self.settings = {"brightness": brightness_setting}
        self.mqtt_client.add_topic_callback(
            brightness_setting.mqtt_topic,
            brightness_setting.on_message,
        )

        self._brightness = options["brightness"]

        all_options = mtrx.RGBMatrixOptions()
        for name, value in options.items():
            setattr(all_options, name, value)

        self.matrix = mtrx.RGBMatrix(options=all_options)
        self.canvas = self.matrix.CreateFrameCanvas()
        self._displayed: _DisplayedFrame | None = None

        self._content: dict[str, ContentBase[Any]] = {}

        self.queue_content_topic = self.mqtt_topic("queue-content")
        self.mqtt_client.add_topic_callback(
            self.queue_content_topic,
            self.request_content,
        )

        self.current_content_topic = self.mqtt_topic("current-content")
        self.content_queue_topic = self.mqtt_topic("content-queue")

        self._content_queue = ContentQueue(
            mqtt_client=self.mqtt_client,
            topic_root=self.content_queue_topic,
        )

        self._content_lock = RLock()
        self._content_thread: Thread | None = None

        # Setting via property to trigger MQTT update
        self.current_content: ContentBase[GridView] | ContentBase[mtrx.Canvas] | None = (
            None
        )

        self._last_progress_publish = 0.0
        self.tick: int = 0
        self.tick_condition = Condition()

        self.array = self.zeros(dtype=np.uint8)

    def _attempt_combination(
        self,
        target_content: DynamicContent,
        combine_with: ContentBase[Any],
    ) -> Combination | None:
        """Combine compatible content, returning None when they must play separately."""
        if not isinstance(combine_with, DynamicContent) or target_content is combine_with:
            return None

        target_children = (
            target_content.content
            if isinstance(target_content, Combination)
            else (target_content,)
        )
        current_children = (
            combine_with.content
            if isinstance(combine_with, Combination)
            else (combine_with,)
        )
        children = tuple(
            {
                id(child): child
                for child in (*current_children, *target_children)
                if _is_requested(child)
            }.values(),
        )
        if len(children) <= 1 or any(
            not self._content_works_with(left, right)
            for index, left in enumerate(children)
            for right in children[index + 1 :]
        ):
            return None

        combination = (
            combine_with
            if isinstance(combine_with, Combination)
            else target_content
            if isinstance(target_content, Combination)
            else cast("Combination", ContentBase.get("combination"))
        )
        combination.priority = min(child.priority for child in children)
        combined_content = self._sort_content(*children)
        if combine_with is not combination and combine_with.active:
            combine_with.stop(StopType.COMBINED, reset_priority=False)

        if combination.content != combined_content:
            combination.update_setting(
                "content",
                value=combined_content,
                invoke_callback=True,
            )

        return combination

    def _content_loop(self) -> None:
        """Run rendering and terminate the service if its worker fails."""
        try:
            self._run_content_loop()
        except Exception:
            LOGGER.exception("Rendering worker failed; terminating for service recovery")
            kill(getpid(), SIGTERM)

    def _run_content_loop(self) -> None:
        """Render queued content, serializing selection with incoming requests."""
        while True:
            with self._content_lock:
                if self._content_queue.empty():
                    self.clear_matrix()
                    # Release ownership before a producer can decide whether to start a worker.
                    self._content_thread = None
                    return

                try:
                    content, parameters = self._get_next_content()
                except Empty:
                    continue

                content.stop_reason = None
                content.active = True
                self.current_content = content

            LOGGER.info(
                "Displaying content %s at priority %s",
                content.id,
                content.priority,
            )
            set_content = (
                self.set_image_swap_canvas
                if content.canvas_count is None
                else self.get_canvas_swap_canvas
            )

            if content.active and (setup_gen := content.setup()) is not None:
                for _ in setup_gen:
                    if not content.active:
                        break

                    set_content()

            self._render_content(content, set_content)
            self._handle_content_stop(parameters, set_content)

    def _render_content(
        self,
        content: ContentBase[Any],
        set_content: Callable[[], None],
    ) -> None:
        """Enter lazy iterators atomically with activation, then render without the lock."""
        with self._content_lock:
            if not content.active:
                return

            frames = iter(content)
            try:
                next(frames)
            except StopIteration:
                return

        try:
            if content.active:
                set_content()

            for _ in frames:
                if not content.active:
                    break

                set_content()
        finally:
            if isinstance(frames, Generator):
                frames.close()

    def _content_works_with(
        self,
        cls_a: type[ContentBase[Any]] | ContentBase[Any],
        cls_b: type[ContentBase[Any]] | ContentBase[Any],
    ) -> bool:
        """Check if the classes are compatible."""
        if not isinstance(cls_a, type):
            cls_a = cls_a.__class__

        if not isinstance(cls_b, type):
            cls_b = cls_b.__class__

        return cls_b in self.content_works_with.get(cls_a, set())

    def _get_next_content(
        self,
        *,
        dry_run: bool = False,
    ) -> tuple[ContentBase[Any], ContentParameters]:
        """Get the next content from the queue and check for available combinations."""
        while True:
            _, next_content, parameters = self._content_queue.get(
                block=False,
                pop=not dry_run,
            )
            if dry_run:
                return next_content, parameters

            if isinstance(next_content, Combination) and (
                len(next_content.content) <= 1
                or any(not _is_requested(child) for child in next_content.content)
            ):
                for child in next_content.content:
                    if _is_requested(child):
                        self._content_queue.add(child, parameters)

                continue

            if not isinstance(next_content, Combination) and not _is_requested(
                next_content,
            ):
                continue

            break

        to_remove = []

        # Check if the new content can be combined with anything else that is queued
        for _, queued_content, q_prms in self._content_queue:
            if (
                isinstance(queued_content, DynamicContent)
                and (
                    combined := self._attempt_combination(
                        queued_content,
                        combine_with=next_content,
                    )
                )
                is not None  # Incompatible content must remain queued for separate playback.
            ):
                # Combination has been created, so overwrite the current content
                next_content = combined

                to_remove.append((queued_content, q_prms))

        for queued_content, q_prms in to_remove:
            self._content_queue.remove(queued_content, q_prms)

        return next_content, parameters

    def _handle_content_stop(
        self,
        parameters: ContentParameters,
        set_content: Callable[[], None],
    ) -> None:
        """Run cancellation cleanup and let queued content interrupt exit frames.

        Args:
            parameters: Request options to keep if the content resumes.
            set_content: Display one frame of the exit animation.
        """
        if self.current_content is None:
            return

        if (
            self.current_content.stop_reason
            not in {
                StopType.PRIORITY,
                StopType.COMBINED,  # Preserve the content's state for reuse in the combination.
                StopType.TRANSFORM_REQUIRED,
            }
            and (teardown_gen := self.current_content.teardown())
        ):
            LOGGER.info(
                "Running teardown sequence for %s",
                self.current_content.id,
            )

            for _ in teardown_gen:
                reason = self.current_content.stop_reason
                if reason in {StopType.PRIORITY, StopType.COMBINED} or (
                    reason in {None, StopType.CANCEL} and not self._content_queue.empty()
                ):
                    break

                set_content()

        self.current_content.active = False

        LOGGER.info("Content `%s` complete", self.current_content.id)

        with self._content_lock:
            if self.current_content.stop_reason in {
                StopType.CANCEL,
                StopType.EXPIRED,
                StopType.COMBINED,
            }:
                return

            remaining = (
                self.current_content.content
                if isinstance(self.current_content, Combination)
                else (self.current_content,)
            )
            for content in remaining:
                if _is_requested(content) and not any(
                    isinstance(queued_content, Combination)
                    and any(child is content for child in queued_content.content)
                    for _, queued_content, _ in self._content_queue
                ):
                    self._content_queue.add(content, parameters)

    @process_exception(logger=LOGGER, raise_after_processing=False)
    def request_content(
        self,
        payload: ContentPayload,
    ) -> None:
        """Apply a display request under the scheduler lock.

        Args:
            payload: Content identifier, priority or removal, and optional parameters.
        """
        with self._content_lock:
            self._queue_content_message(payload)

    def _queue_content_message(self, payload: ContentPayload) -> None:
        """Apply a content request while holding the scheduler lock.

        Args:
            payload: Display request or cancellation.

        Raises:
            ValueError: If the supplied priority is not finite.
        """
        target_content = self._content[payload["id"]]
        priority = payload["priority"]
        if priority is not None and not isfinite(priority):
            raise ValueError("Content priority must be finite")

        target_content.priority = const.MAX_PRIORITY if priority is None else priority
        parameters = payload.get("parameters", {})

        if target_content.priority == const.MAX_PRIORITY:  # i.e. null, i.e. de-queue
            self._remove_content(target_content)
            return

        target_content.priority = round(
            max(
                min(float(target_content.priority), const.MAX_PRIORITY),
                -const.MAX_PRIORITY,
            ),
            3,
        )

        if target_content.stop_reason in {StopType.CANCEL, StopType.EXPIRED}:
            target_content.stop_reason = None
            if isinstance(self.current_content, Combination) and any(
                child is target_content for child in self.current_content.content
            ):
                # A draining iterator cannot service a fresh request.
                if self.current_content.active:
                    self.current_content.stop(StopType.TRANSFORM_REQUIRED)
                else:
                    self._content_queue.add(target_content, parameters)

                return

        # If they're both dynamic, they could be combined
        if isinstance(target_content, DynamicContent) and self.current_content:
            target_content = (
                self._attempt_combination(target_content, self.current_content)
                or target_content
            )

        if self.current_content is target_content:
            LOGGER.debug(
                "Updating %s priority to %s",
                target_content.id,
                target_content.priority,
            )
            self.current_content.priority = target_content.priority
            self._interrupt_for_queued_content()
            return

        if (
            isinstance(self.current_content, Combination)
            and target_content in self.current_content.content
        ):
            LOGGER.debug(
                "Content %r is already in combination %r, not adding to queue",
                target_content.id,
                ", ".join(c.id for c in self.current_content.content),
            )
            return

        # Add it to the queue, this will get picked up within the _content_loop
        self._content_queue.add(target_content, parameters)

        LOGGER.info(
            "Added content with ID `%s` to queue with priority %s",
            target_content.id,
            target_content.priority,
        )

        self._interrupt_for_queued_content()
        self._start_content_thread()

    def _interrupt_for_queued_content(self) -> None:
        """Yield to the queue when its first request outranks the current content."""
        if self.current_content is None or self.current_content.stop_reason in {
            StopType.PRIORITY,
            StopType.COMBINED,
            StopType.CANCEL,
        }:
            return

        # A fresh request can arrive before the cancelled frame has finished cleanup.
        if not self.current_content.active and self.current_content.stop_reason is None:
            return

        try:
            priority, _, _ = self._content_queue.get(pop=False)
        except Empty:
            return

        if priority < self.current_content.priority:
            self.current_content.stop(StopType.PRIORITY, reset_priority=False)

    def _finish_child(self, combination: Combination, child: DynamicContent) -> None:
        """Serialize child retirement with display requests.

        Args:
            combination: Group whose iterator is rendering.
            child: Layer that finished drawing.
        """
        with self._content_lock:
            if not combination.active:
                return

            # Editing another layer can detach and re-add this child between frames.
            if not child.active and _is_requested(child):
                combination.stop(StopType.TRANSFORM_REQUIRED)
                return

            combination.remove_child(child)
            if combination.active:
                self._reconsider_combination(combination)

    def _reconsider_combination(self, combination: Combination) -> None:
        """Give waiting content precedence over lower-priority survivors.

        Args:
            combination: Displayed group including any draining children.
        """
        combination.priority = min(
            (child.priority for child in combination.content if _is_requested(child)),
            default=const.MAX_PRIORITY,
        )
        self._interrupt_for_queued_content()

    def _remove_content(self, target_content: ContentBase[Any]) -> None:
        """Cancel active or queued content, including a suspended round.

        Args:
            target_content: Content whose display request was withdrawn.
        """
        for _, ctnt, prms in tuple(self._content_queue):
            if ctnt is target_content:
                self._content_queue.remove(ctnt, prms)
                if ctnt.stop_reason is StopType.PRIORITY:
                    ctnt.stop(StopType.CANCEL)
                    # Run synchronous cleanup without playing an exit animation over the alert.
                    ctnt.teardown()

                LOGGER.info(
                    "Removed content with ID `%s` from queue",
                    target_content.id,
                )
            elif isinstance(ctnt, Combination) and any(
                child is target_content for child in ctnt.content
            ):
                self._content_queue.remove(ctnt, prms)
                for child in ctnt.content:
                    if child is not target_content:
                        self._content_queue.add(child, prms)

        if self.current_content is target_content:
            LOGGER.info(
                "Cancelling current content with ID `%s`",
                target_content.id,
            )
            self.current_content.stop(StopType.CANCEL)
        elif isinstance(self.current_content, Combination) and any(
            child is target_content for child in self.current_content.content
        ):
            target_content.stop(StopType.CANCEL)
            self._reconsider_combination(self.current_content)
            LOGGER.info(
                "Removed content with ID `%s` from combination",
                target_content.id,
            )

    def _sort_content(self, *content: ContentBase[Any]) -> tuple[ContentBase[Any], ...]:
        """Order compatible layers from background to foreground.

        Args:
            content: Requested layers in scheduler order.

        Returns:
            Draw order, with rain over the print and clock and progress on top.
        """
        if override_ids := self.COMBINATION_OVERRIDES.get(
            tuple(sorted(c.id for c in content)),
        ):
            return ContentBase.get_many(override_ids)

        return tuple(
            sorted(
                content,
                key=lambda c: (
                    c.id == "print-progress",
                    c.id == "raining-grid",
                    not c.IS_OPAQUE,
                    -c.priority,
                ),
            ),
        )

    def _start_content_thread(self) -> None:
        """Start a worker unless one already owns the queue."""
        with self._content_lock:
            if self._content_thread is not None:
                return

            self._content_thread = Thread(target=self._content_loop)
            self._content_thread.start()

    def clear_matrix(self) -> None:
        """Clear the matrix."""
        if self.current_content is not None:
            LOGGER.warning(
                "Clearing matrix with content %r still active at priority %f",
                self.current_content.id,
                self.current_content.priority,
            )
        self.current_content = None

        with frame_trace(self._tracer, "blank", "none") as span:
            self.canvas.Clear()
            if span is not None:
                span.add_event("canvas.cleared")

            self.swap_canvas(span=span)

        LOGGER.info("Matrix cleared")

    def get_canvas_swap_canvas(self) -> None:
        """Get the canvas and swap it."""
        with frame_trace(
            self._sample_tracer(),
            "prepared",
            type(self.current_content).__name__,
        ) as span:
            canvas = self.current_content.get_content()  # type: ignore[union-attr]
            if span is not None:
                span.add_event("canvas.selected")

            self.swap_canvas(canvas, span=span)

    def new_canvas(self, image: Image.Image | None = None) -> mtrx.Canvas:
        """Return a new canvas, optionally with an image."""
        canvas = cast("mtrx.Canvas", self.matrix.CreateFrameCanvas())

        if image is not None:
            # Handle transparency by compositing onto black background
            if image.mode in {"RGBA", "LA"}:
                # Create a black background and composite the image onto it
                background = Image.new("RGB", image.size, (0, 0, 0))
                background.paste(image, mask=image.split()[-1])
                image = background
            elif image.mode == "P" and "transparency" in image.info:
                # Convert palette mode with transparency to RGBA first, then composite
                image = image.convert("RGBA")
                background = Image.new("RGB", image.size, (0, 0, 0))
                background.paste(image, mask=image.split()[-1])
                image = background
            else:
                image = image.convert("RGB")

            canvas.SetImage(image, 0, 0, _USE_UNSAFE_PILLOW_POINTER)

        return canvas

    def register_content(self, *content: ContentBase[Any]) -> None:
        """Register content and subscribe to its external controls.

        Args:
            *content: Display items managed by this matrix.
        """
        for c in content:
            c.validate_setup()

            self._content[c.id] = c
            if isinstance(c, Combination):
                c.on_child_finished = self._finish_child

            setting: Setting[Any]
            for setting in getattr(c, "settings", {}).values():
                setting.matrix = self

            LOGGER.info("Added content with ID `%s`", c.id)

            if isinstance(c, PreDefinedContent):
                c.generate_canvases(self.new_canvas)

            if hasattr(c, "settings"):
                for setting in c.settings.values():
                    # Only the scheduler owns membership. The audio worker consumes
                    # the retained snapshot, which can lag the next transition.
                    if isinstance(c, Combination) and setting.slug == "content":
                        continue

                    setting.subscribe(self.mqtt_client)

    def set_image_swap_canvas(self) -> None:
        """Present the composed pixels and any visible clock override on each tick."""
        with frame_trace(
            self._sample_tracer(),
            "dynamic",
            type(self.current_content).__name__,
        ) as span:
            content_array = self.current_content.get_content()  # type: ignore[union-attr]

            self.array.fill(0)

            x, y = self.current_content.position  # type: ignore[union-attr]

            self.array[
                y : y + self.current_content.height,  # type: ignore[union-attr]
                x : x + self.current_content.width,  # type: ignore[union-attr]
            ] = content_array

            content = self.current_content
            override: tuple[int, NDArray[np.bool_]] | None
            if isinstance(content, Clock) and content.independent_brightness:
                override = content.brightness, content.pixels != 0
            elif isinstance(content, Combination):
                override = content.clock_override
            else:
                override = None

            with self._content_lock:
                frame = self._snapshot_frame(override, x, y)
                if (
                    frame is not None
                    and self._displayed is not None
                    and frame == self._displayed
                ):
                    if span is not None:
                        span.add_event("canvas.reused")

                    # A self-swap returns the visible canvas. Keep the spare for drawing.
                    self.matrix.SwapOnVSync(self._displayed.canvas)
                    self._finish_swap(span)
                    return

                if override is None or not self.brightness:
                    self._upload_frame(span)
                    self.swap_canvas(self.canvas, span=span)
                else:
                    self._draw_clock(span, *override, x, y)

                self._displayed = frame

    def _snapshot_frame(
        self,
        override: tuple[int, NDArray[np.bool_]] | None,
        x: int,
        y: int,
    ) -> _DisplayedFrame | None:
        """Capture all inputs that affect native pixel encoding.

        Args:
            override: Brightness and visible strokes of an independent clock.
            x: Left edge of the content on the panel.
            y: Top edge of the content on the panel.

        Returns:
            An immutable frame for comparison, or None for the emulator.
        """
        if mtrx.EMULATED:
            return None

        clock = None
        if override is not None:
            level, mask = override
            clock = (x, y, level, mask.shape, mask.tobytes())

        return _DisplayedFrame(self.canvas, self.array.tobytes(), self.brightness, clock)

    def _upload_frame(self, span: Span | None) -> None:
        """Send the prepared RGB image to the back buffer.

        Args:
            span: Active frame trace, if sampled.
        """
        image = Image.fromarray(self.array, "RGBA").convert("RGB")
        if span is not None:
            span.add_event("image.prepared")

        self.canvas.SetImage(image, 0, 0, _USE_UNSAFE_PILLOW_POINTER)
        if span is not None:
            span.add_event("canvas.uploaded")

    def _draw_clock(
        self,
        span: Span | None,
        level: int,
        mask: NDArray[np.bool_],
        x: int,
        y: int,
    ) -> None:
        """Apply absolute brightness only to visible clock strokes and swap.

        Args:
            span: Active frame trace, if sampled.
            level: Clock brightness percentage.
            mask: Visible glyph pixels relative to the rendered content.
            x: Content's horizontal offset.
            y: Content's vertical offset.
        """
        rows, cols = mask.nonzero()
        rows += y
        cols += x

        if mtrx.EMULATED:
            # The emulator applies one brightness multiplier at swap time.
            rgb = self.array[:, :, :3]
            rgb[:] = rgb * (self.brightness / 100)
            self.array[rows, cols, :3] = round(255 * level / 100)
            self._upload_frame(span)
            self.canvas.brightness = 100
            try:
                self.swap_canvas(self.canvas, span=span)
            finally:
                self.canvas.brightness = self.brightness

            return

        # The Pi encodes brightness into each pixel when writing the back buffer.
        self._upload_frame(span)
        self.canvas.brightness = level
        try:
            for col, row in zip(cols.tolist(), rows.tolist(), strict=True):
                self.canvas.SetPixel(col, row, 255, 255, 255)
        finally:
            self.canvas.brightness = self.brightness

        self.swap_canvas(self.canvas, span=span)

    def _sample_tracer(self) -> Tracer | None:
        """Select at most one active frame per thirty seconds.

        Returns:
            The exporter-backed tracer when the sampling interval has elapsed.
        """
        if self._tracer is None or (now := monotonic()) < self._next_frame_trace:
            return None

        self._next_frame_trace = now + 30
        return self._tracer

    def swap_canvas(
        self,
        content: mtrx.Canvas | None = None,
        /,
        *,
        span: Span | None = None,
    ) -> None:
        """Swap at VSync and wake the tick consumers.

        Args:
            content: Prepared canvas, defaulting to the drawing canvas.
            span: Sampled frame receiving the swap completion time.
        """
        self._displayed = None
        self.canvas = self.matrix.SwapOnVSync(content or self.canvas)
        self._finish_swap(span)

    def _finish_swap(self, span: Span | None) -> None:
        """Report a completed VSync and wake any transition waiting on this tick.

        Args:
            span: Trace for the current frame, when sampled.
        """
        if span is not None:
            span.add_event("vsync.complete")

        self.tick += 1

        if (
            now := monotonic()
        ) - self._last_progress_publish >= self.PROGRESS_PUBLISH_INTERVAL:
            self.mqtt_client.publish(
                topic=self.mqtt_topic("render-progress"),
                payload=dumps({"frame": self.tick, "rendered_at": time()}),
                retain=True,
            )
            self._last_progress_publish = now

        if self.tick_condition.acquire(timeout=const.TICK_LENGTH):
            try:
                self.tick_condition.notify_all()
            finally:
                self.tick_condition.release()

    def zeros(self, *, dtype: DTypeLike = np.int_) -> NDArray[Any]:
        """Return a grid of zeros."""
        return np.zeros((self.height, self.width, 4), dtype=dtype)

    @classmethod
    def mqtt_topic(cls, suffix: str) -> str:
        """Create an MQTT topic with the given suffix."""
        return "/" + "/".join(
            to_kebab_case(const.HOSTNAME, cls.__name__, *suffix.split("/")),
        )

    @property
    def active(self) -> bool:
        """Whether content is currently playing."""
        return self.current_content is not None and self.current_content.active

    @property
    def dimensions(self) -> Dimensions:
        """Dimensions of the matrix."""
        return {
            "height": self.height,
            "width": self.width,
        }

    @property
    def height(self) -> int:
        """Height of the matrix."""
        return int(self.matrix.height)

    @property
    def width(self) -> int:
        """Width of the matrix."""
        return int(self.matrix.width)

    @property
    def brightness(self) -> int:
        """Brightness of the matrix."""
        return self._brightness

    @brightness.setter
    def brightness(self, value: int) -> None:
        """Apply the hardware brightness and refresh sleeping content.

        Args:
            value: The matrix brightness as a percentage.
        """
        with self._content_lock:
            self._brightness = value
            self.matrix.brightness = value

        LOGGER.debug("Set brightness to %s (%i)", value, self.tick)

        # An idle panel already displays black. Its spare canvas can hold the last frame.
        if (content := self.current_content) is not None and content.is_sleeping:
            self.swap_canvas()

    @property
    def current_content(self) -> ContentBase[Any] | None:
        """Currently displaying content."""
        return self._current_content

    @current_content.setter
    def current_content(self, value: ContentBase[Any] | None) -> None:
        """Report changes to the active content and its attributes.

        Args:
            value: Displayed content, or None for a blank panel.
        """
        self._current_content = value
        self._publish_current_content()
        LOGGER.info("Current Content: %s", value.id if value is not None else None)

    def publish_content_state(self) -> None:
        """Refresh the displayed content and pending requests together on discovery."""
        with self._content_lock:
            self._publish_current_content()
            self._content_queue.send_mqtt_messages()

    def _publish_current_content(self) -> None:
        """Publish the active ID or clear it when the panel is idle."""
        content = self.current_content
        self.mqtt_client.publish(
            topic=self.current_content_topic,
            payload=content.id if content is not None else None,
            retain=True,
        )
        self.publish_attributes()

    def publish_attributes(self) -> None:
        """Retain the displayed content's attributes for new subscribers."""
        content = self.current_content
        self.mqtt_client.publish(
            topic=f"{self.current_content_topic}/attributes",
            payload=content.mqtt_attributes if content is not None else "{}",
            retain=True,
        )

    def __del__(self) -> None:
        """Clear the matrix when the object is deleted."""
        self.clear_matrix()

    def setting_update_callback(self, *_: Any, **__: Any) -> None:
        """Generate the frame rulesets for the matrix."""
        raise NotImplementedError
