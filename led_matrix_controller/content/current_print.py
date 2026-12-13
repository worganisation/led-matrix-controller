"""A clock-compatible preview of the file currently printing on OctoPi."""

from __future__ import annotations

import logging
import re
from collections.abc import (
    Callable,  # ruff: ignore[typing-only-standard-library-import] — DynamicContent resolves dataclass hints at runtime.
)
from dataclasses import dataclass, field
from enum import StrEnum, auto
from threading import RLock, Timer
from time import monotonic, time
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal

import numpy as np
from content.base import GridView, StopType
from content.dynamic_content import DynamicContent
from content.setting import ParameterSetting
from print_preview.bed import PARK_FRAMES, prepare_frames, spinning_frames, strip_width
from print_preview.protocol import DIRECTORY, STATE_TOPIC
from pydantic import BaseModel, Field, ValidationError

if TYPE_CHECKING:
    from collections.abc import Generator

    from numpy.typing import NDArray
    from print_preview.timeline import Timeline
    from utils.mqtt import MqttClient

LOGGER = logging.getLogger(__name__)
COLOUR_TOPIC = "prusa/preview/colour"
CHANNEL_MAX = 255
MINT = (101, 255, 222)
MODEL_TURN_SECONDS = 4


class PrintView(StrEnum):
    """Selectable views of the same verified print."""

    LIVE_PRINT_BED = auto()
    SPINNING_MODEL = auto()


class PreviewState(BaseModel):
    """Retained lease for a file under the companion service's runtime directory."""

    run: Annotated[str, Field(pattern=r"^(?:[0-9a-f]{32}-[a-z0-9_]+)?$")]
    phase: Literal["idle", "thumbnail", "ready", "finished"]
    position: Annotated[int | None, Field(ge=0, strict=True)] = None
    size: Annotated[int | None, Field(gt=0, strict=True)] = None
    paused: bool = False
    completion: Annotated[float | None, Field(ge=0, le=100)] = None
    expires: Annotated[float, Field(allow_inf_nan=False)]


@dataclass(slots=True)
class Playback:
    """A prepared sequence and its own clock, independent of queue selection."""

    frames: tuple[NDArray[np.uint8], ...]
    view: PrintView
    timeline: Timeline | None
    started: float
    frozen: float | None = None

    def set_paused(self, *, paused: bool) -> None:
        """Suspend or resume the preview clock without jumping ahead.

        Args:
            paused: Whether OctoPrint has suspended this job.
        """
        if paused and self.frozen is None:
            self.frozen = monotonic()
        elif not paused and self.frozen is not None:
            self.started += monotonic() - self.frozen
            self.frozen = None

    def elapsed(self, now: float) -> float:
        """Read the active time since this window was requested.

        Args:
            now: Monotonic observation time.

        Returns:
            Seconds of playback excluding paused time.
        """
        return (self.frozen if self.frozen is not None else now) - self.started

    def frame(self) -> NDArray[np.uint8]:
        """Play the selected orbit or sample the rolling print timeline.

        Returns:
            Ready-to-display panel pixels.
        """
        frames = self.frames
        elapsed = self.elapsed(monotonic())
        if self.view is PrintView.SPINNING_MODEL:
            return frames[int(elapsed * len(frames) / MODEL_TURN_SECONDS) % len(frames)]

        if self.timeline:
            return frames[min(self.timeline.index(elapsed), len(frames) - 1)]

        index = int(elapsed * 10)
        if index >= PARK_FRAMES:
            index = PARK_FRAMES + (index - PARK_FRAMES) % (len(frames) - PARK_FRAMES)

        return frames[index]


@dataclass(slots=True, kw_only=True)
class CurrentPrint(DynamicContent):
    """Show the live bed or the complete model of the currently confirmed print."""

    IS_OPAQUE: ClassVar[bool] = True
    view: Annotated[
        PrintView,
        ParameterSetting(icon="mdi:printer-3d", invoke_settings_callback=True),
    ] = PrintView.LIVE_PRINT_BED
    size: Annotated[
        int,
        ParameterSetting(
            minimum=10,
            maximum=100,
            icon="mdi:resize",
            unit_of_measurement="%",
            display_mode="slider",
            invoke_settings_callback=True,
        ),
    ] = 100
    frame_rate: Annotated[
        int,
        ParameterSetting(
            minimum=1,
            maximum=60,
            icon="mdi:filmstrip",
            unit_of_measurement="fps",
            display_mode="slider",
            validator=lambda value: not isinstance(value, bool),
        ),
    ] = 16
    _colour: tuple[int, int, int] = field(default=MINT, repr=False)
    _enabled: bool = field(default=True, repr=False)
    _state: PreviewState | None = field(default=None, repr=False)
    _playback: Playback | None = field(default=None, repr=False)
    _lock: RLock = field(default_factory=RLock, repr=False)
    _refresh: Timer | None = field(default=None, repr=False)
    _expiry: Timer | None = field(default=None, repr=False)
    _queue: Callable[[float | None], None] | None = field(default=None, repr=False)
    _progress: Callable[[float | None], None] | None = field(default=None, repr=False)
    _generation: int = field(default=0, repr=False)

    def attach(
        self,
        client: MqttClient,
        queue: Callable[[float | None], None],
        progress: Callable[[float | None], None],
    ) -> None:
        """Connect retained preview leases and the HA colour picker to the scheduler.

        Args:
            client: Existing display MQTT client.
            queue: Add or clear this item through the matrix scheduler.
            progress: Update the independent bar from the same job lease.
        """
        self._queue = queue
        self._progress = progress
        client.add_topic_callback(STATE_TOPIC, self.receive, qos=1)

        def restore_rgb(value: str | None) -> None:
            """Restore the last retained colour without echoing a command.

            Args:
                value: Incoming MQTT setting value.
            """
            self._rgb(value)

        client.add_text_topic_callback(f"{COLOUR_TOPIC}/rgb/state", restore_rgb)
        client.add_text_topic_callback(f"{COLOUR_TOPIC}/power/state", self._power)

        def set_rgb(value: str | None) -> None:
            """Retain valid RGB commands as the authoritative colour state.

            Args:
                value: Incoming MQTT setting value.
            """
            if value and self._rgb(value):
                client.publish(f"{COLOUR_TOPIC}/rgb/state", value, qos=1, retain=True)

        def set_power(value: str | None) -> None:
            """Retain the owner's preview visibility setting.

            Args:
                value: Incoming MQTT setting value.
            """
            if value in {"ON", "OFF"}:
                client.publish(f"{COLOUR_TOPIC}/power/state", value, qos=1, retain=True)

        def publish_settings(_request: str | None) -> None:
            """Publish defaults or the RGB and power values restored by the broker.

            Args:
                _request: Incoming request.
            """
            client.publish(
                f"{COLOUR_TOPIC}/rgb/state",
                ",".join(map(str, self._colour)),
                qos=1,
                retain=True,
            )
            client.publish(
                f"{COLOUR_TOPIC}/power/state",
                "ON" if self._enabled else "OFF",
                qos=1,
                retain=True,
            )

        # A non-retained round trip runs after the broker delivers saved settings.
        client.add_text_topic_callback(f"{COLOUR_TOPIC}/sync", publish_settings)
        client.add_connect_callback(
            lambda: client.publish(f"{COLOUR_TOPIC}/sync", "sync"),
        )
        client.add_text_topic_callback(f"{COLOUR_TOPIC}/set", set_rgb)
        client.add_text_topic_callback(f"{COLOUR_TOPIC}/power/set", set_power)

    def _rgb(self, value: str | None) -> bool:
        """Apply a comma-separated RGB triplet, returning whether it was valid.

        Args:
            value: Incoming MQTT setting value.

        Returns:
            Whether the value was a valid RGB triplet.
        """
        if not value or not re.fullmatch(
            r"\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*",
            value,
        ):
            return False
        r, g, b = map(int, value.split(","))
        if max(r, g, b) > CHANNEL_MAX:
            return False

        with self._lock:
            if self._colour != (r, g, b):
                self._colour = (r, g, b)
                self._schedule()
        return True

    def _power(self, value: str | None) -> None:
        """Hide or restore the current preview from the colour picker's power control.

        Args:
            value: Incoming MQTT setting value.
        """
        with self._lock:
            if value in {"ON", "OFF"} and self._enabled != (value == "ON"):
                self._enabled = value == "ON"
                self._schedule()

    def receive(self, payload: object) -> None:
        """Apply a retained lease, reloading frames only when the asset changes.

        Args:
            payload: Decoded message published on the preview topic.
        """
        try:
            state = PreviewState.model_validate(payload)
        except ValidationError:
            LOGGER.warning("Cannot confirm print preview state")
            with self._lock:
                self._clear()
            return

        with self._lock:
            previous = self._state
            if self._expiry:
                self._expiry.cancel()
            if not state.run or state.expires <= time():
                self._clear()
                return

            self._state = state
            self._expiry = Timer(state.expires - time(), self._expire, args=(state,))
            self._expiry.daemon = True
            self._expiry.start()
            if (
                previous is None
                or state.run != previous.run
                or previous.expires <= time()
            ):
                self._drop_frames()

            if self._playback:
                self._playback.set_paused(paused=state.paused)

            if self._progress and (
                not self._playback or self._playback.view is PrintView.SPINNING_MODEL
            ):
                self._progress(state.completion)

            if (
                not previous
                or (state.run, state.phase, state.size)
                != (previous.run, previous.phase, previous.size)
                or previous.expires <= time()
            ):
                self._schedule()
            elif state.position != previous.position or previous.paused != state.paused:
                self._advance(previous.position, state)
            elif not self._playback and not (self._refresh and self._refresh.is_alive()):
                self._schedule()

    def _advance(self, start: int | None, state: PreviewState) -> None:
        """Keep one render in flight while the same job advances.

        Args:
            start: Previously confirmed file position.
            state: Latest report for the same run and asset.
        """
        if (
            state.phase != "ready"
            or start is None
            or state.position is None
            or not start <= state.position <= (state.size or 0)
        ):
            self._schedule()
            return

        if self._playback and (self.view is PrintView.SPINNING_MODEL or state.paused):
            return

        # A running worker publishes its window before extending it to the latest report.
        if not self._refresh or not self._refresh.is_alive():
            self._schedule(start)

    def _expire(self, state: PreviewState) -> None:
        """Release the item if the timer still owns its lease.

        Args:
            state: Render lease associated with this operation.
        """
        with self._lock:
            if self._state is state:
                self._clear()

    def _clear(self) -> None:
        """Invalidate outstanding decodes and release this item from the queue."""
        self._state = None
        if self._progress:
            self._progress(None)
        self._generation += 1
        if self._refresh:
            self._refresh.cancel()
        self._drop_frames()

    def _drop_frames(self) -> None:
        """Discard decoded pixels and release only the preview's display request."""
        self.pixels = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        if self._playback:
            self._playback = None
            if self._queue:
                self._queue(None)

            if self._progress and self._state:
                self._progress(self._state.completion)

    def setting_update_callback(self, update_setting: str | None = None) -> None:
        """Prepare the selected view at the latest confirmed position and size.

        Args:
            update_setting: Changed content setting.
        """
        if update_setting in {"view", "size"}:
            with self._lock:
                self._schedule()

    def _schedule(self, previous_position: int | None = None) -> None:
        """Coalesce changes and prepare upcoming motion off the display loop.

        Args:
            previous_position: Previous byte offset when reusing cached frames.
        """
        self._generation += 1
        if self._refresh:
            self._refresh.cancel()

        state = self._state
        if not self._enabled or not state or state.phase not in {"ready", "finished"}:
            self._drop_frames()
            return

        if (
            state.position is None
            or not state.size
            or state.position > state.size
            or (state.phase == "finished" and state.position != state.size)
        ):
            self._drop_frames()
            return

        self._refresh = Timer(
            0.08,
            self._load,
            args=(
                state,
                self._generation,
                self.size,
                self._colour,
                previous_position,
                monotonic(),
            ),
        )
        self._refresh.daemon = True
        self._refresh.start()

    def _load(
        self,
        state: PreviewState,
        generation: int,
        size: int,
        colour: tuple[int, int, int],
        previous_position: int | None,
        requested: float,
    ) -> None:
        """Decode a snapshot off-thread and swap it in if still requested.

        Args:
            state: Render lease associated with this operation.
            generation: Decode request sequence used to discard late completions.
            size: Selected percentage of the panel.
            colour: Desired model RGB colour.
            previous_position: Previous byte offset when reusing cached frames.
            requested: Monotonic time of the update, before rendering began.
        """
        if state.position is None or not state.size:
            return

        directory = DIRECTORY / state.run
        view = self.view
        finished = state.phase == "finished"
        timeline = None
        playback = self._playback
        try:
            if view is PrintView.SPINNING_MODEL:
                frames = spinning_frames(directory, colour, size)
            else:
                reusable = previous_position is not None and strip_width(
                    previous_position / state.size,
                ) == strip_width(state.position / state.size)
                frames, timeline = prepare_frames(
                    directory,
                    state.position,
                    state.size,
                    colour,
                    size,
                    finished=finished,
                    frame_rate=self.frame_rate,
                    previous=playback.timeline if playback else None,
                    elapsed=playback.elapsed(requested) if playback else 0.0,
                    cached=playback.frames if playback and reusable else (),
                )
        except (ValueError, OSError, IndexError, EOFError):
            LOGGER.warning("Cannot load print view %s", view)
            with self._lock:
                if generation == self._generation:
                    self._drop_frames()
            return

        with self._lock:
            if (
                generation != self._generation
                or not self._state
                or self._state.expires <= time()
            ):
                return

            self._refresh = None
            self._show(self._state, frames, view, timeline, requested)
            if (
                timeline
                and not self._state.paused
                and self._state.position != state.position
            ):
                self._schedule(state.position)

    def _show(
        self,
        state: PreviewState,
        frames: tuple[NDArray[np.uint8], ...],
        view: PrintView,
        timeline: Timeline | None,
        requested: float,
    ) -> None:
        """Hand prepared frames to the panel without resetting its active clock.

        Args:
            state: Latest confirmed lease for this run.
            frames: Compositable pixels for the new window.
            view: Selected presentation of the current job.
            timeline: Motion clock, or None for a rotating view.
            requested: Monotonic time at which rendering was requested.
        """
        previous = self._playback
        if previous and previous.view is view and not previous.timeline and not timeline:
            previous.frames = frames
            return

        now = monotonic()
        started = requested if timeline else now
        if timeline and previous and previous.timeline:
            started = timeline.aligned_start(
                previous.timeline,
                previous.elapsed(now),
                now,
                requested,
            )

        self._playback = Playback(frames, view, timeline, started)
        self._playback.set_paused(paused=state.paused)
        if self._progress:
            self._progress(state.completion if view is PrintView.SPINNING_MODEL else None)

        if previous is None and self._queue:
            self._queue(4)

    def refresh_content(self) -> Generator[None, None, None]:
        """Pick a prepared frame, retaining the job clock across interruptions.

        Yields:
            A panel tick while the print lease is live.
        """
        playback = self._playback
        state = self._state
        if not playback or not state or state.expires <= time():
            self.stop(StopType.EXPIRED)
            return

        self.pixels[:] = playback.frame()
        yield

    def get_content(self) -> GridView:
        """Return the current compositable RGBA frame.

        Returns:
            The prepared 64x64 RGBA frame.
        """
        return self.pixels
