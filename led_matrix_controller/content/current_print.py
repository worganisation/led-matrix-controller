"""A clock-compatible preview of the file currently printing on OctoPi."""

from __future__ import annotations

import logging
import re
from bisect import bisect_right
from collections.abc import (
    Callable,  # ruff: ignore[typing-only-standard-library-import] — DynamicContent resolves dataclass hints at runtime.
)
from dataclasses import dataclass, field
from itertools import accumulate
from json import dumps
from threading import RLock, Timer
from time import monotonic, time
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal

import numpy as np
from content.base import GridView, StopType
from content.dynamic_content import DynamicContent
from content.setting import ParameterSetting
from PIL import Image, ImageOps, ImageSequence
from print_preview.protocol import DIRECTORY, STATE_TOPIC
from pydantic import BaseModel, Field, ValidationError

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

    from utils.mqtt import MqttClient

LOGGER = logging.getLogger(__name__)
COLOUR_TOPIC = "prusa/preview/colour"
CHANNEL_MAX = 255
MINT = (101, 255, 222)


class PreviewState(BaseModel):
    """Retained lease for a file under the companion service's runtime directory."""

    run: Annotated[str, Field(pattern=r"^(?:[0-9a-f]{32}-[a-z0-9_]+)?$")]
    phase: Literal["idle", "thumbnail", "ready"]
    expires: Annotated[float, Field(allow_inf_nan=False)]


@dataclass(slots=True, kw_only=True)
class CurrentPrint(DynamicContent):
    """Play decoded preview frames, expiring immediately whenever the lease is idle."""

    IS_OPAQUE: ClassVar[bool] = True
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
    _colour: tuple[int, int, int] = field(default=MINT, repr=False)
    _enabled: bool = field(default=True, repr=False)
    _state: PreviewState | None = field(default=None, repr=False)
    _playback: tuple[tuple[GridView, ...], tuple[int, ...], float] | None = field(
        default=None,
        repr=False,
    )
    _lock: RLock = field(default_factory=RLock, repr=False)
    _refresh: Timer | None = field(default=None, repr=False)
    _expiry: Timer | None = field(default=None, repr=False)
    _queue: Callable[[float | None], None] | None = field(default=None, repr=False)
    _loaded_phase: str | None = field(default=None, repr=False)
    _generation: int = field(default=0, repr=False)

    def attach(self, client: MqttClient, queue: Callable[[float | None], None]) -> None:
        """Connect retained preview leases and the HA colour picker to the scheduler.

        Args:
            client: Existing display MQTT client.
            queue: Add or clear this item through the matrix scheduler.
        """
        self._queue = queue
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

        def discover(status: str | None = "online") -> None:
            """Advertise the RGB picker when the broker or Home Assistant connects.

            Args:
                status: Home Assistant birth or availability message.
            """
            if status == "online":
                client.publish(
                    "homeassistant/light/mtrxpi_current_print_colour/config",
                    dumps({
                        "name": "Prusa Preview Colour",
                        "unique_id": "mtrxpi_current_print_colour",
                        "device": {"identifiers": ["mtrxpi"], "name": "MtrxPi"},
                        "command_topic": f"{COLOUR_TOPIC}/power/set",
                        "state_topic": f"{COLOUR_TOPIC}/power/state",
                        "rgb_command_topic": f"{COLOUR_TOPIC}/set",
                        "rgb_state_topic": f"{COLOUR_TOPIC}/rgb/state",
                    }),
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
        client.add_connect_callback(discover)
        client.add_text_topic_callback("homeassistant/status", discover)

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
            LOGGER.warning("Ignoring malformed print preview state")
            return

        with self._lock:
            previous = self._state
            if self._expiry:
                self._expiry.cancel()
            if state.phase == "idle" or not state.run or state.expires <= time():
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
            if (
                self._playback is None
                or previous is None
                or self._loaded_phase != state.phase
            ):
                self._schedule()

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
        self._generation += 1
        if self._refresh:
            self._refresh.cancel()
        self._drop_frames()

    def _drop_frames(self) -> None:
        """Discard decoded pixels and release only the preview's display request."""
        self._playback = None
        self.pixels = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        self._loaded_phase = None
        if self._queue:
            self._queue(None)

    def setting_update_callback(self, update_setting: str | None = None) -> None:
        """Rebuild scaled pixels after a size change, preserving print and clock state.

        Args:
            update_setting: Changed content setting.
        """
        if update_setting == "size":
            with self._lock:
                self._schedule()

    def _schedule(self) -> None:
        """Coalesce slider and colour changes away from the display loop."""
        self._generation += 1
        if self._refresh:
            self._refresh.cancel()
        if not self._enabled:
            self._drop_frames()
            return

        if self._state:
            self._refresh = Timer(
                0.08,
                self._load,
                args=(self._state, self._generation, self.size, self._colour),
            )
            self._refresh.daemon = True
            self._refresh.start()

    def _load(
        self,
        state: PreviewState,
        generation: int,
        size: int,
        colour: tuple[int, int, int],
    ) -> None:
        """Decode a snapshot off-thread and swap it in if still requested.

        Args:
            state: Render lease associated with this operation.
            generation: Decode request sequence used to discard late completions.
            size: Selected percentage of the panel.
            colour: Desired model RGB colour.
        """
        path = (
            DIRECTORY
            / state.run
            / ("ready.gif" if state.phase == "ready" else "thumbnail.png")
        )
        try:
            frames, ends = decode_frames(path, size, colour)
        except (ValueError, OSError):
            LOGGER.warning("Cannot load preview asset %s", path.name)
            return

        with self._lock:
            if (
                generation != self._generation
                or not self._state
                or self._state.expires <= time()
            ):
                return
            first = self._playback is None
            self._loaded_phase = state.phase
            self._playback = (frames, ends, monotonic())
            if first and self._queue:
                self._queue(4)

    def refresh_content(self) -> Generator[None, None, None]:
        """Expire an empty selection before yielding, otherwise advance at GIF timing.

        Yields:
            A display tick while an asset is available.
        """
        playback = self._playback
        state = self._state
        if not playback or not state or state.expires <= time():
            self.stop(StopType.EXPIRED)
            return

        frames, ends, started = playback
        elapsed = int((monotonic() - started) * 1000) % ends[-1]
        self.pixels = frames[bisect_right(ends, elapsed)]
        yield

    def get_content(self) -> GridView:
        """Return the current compositable RGBA frame.

        Returns:
            The prepared 64x64 RGBA frame.
        """
        return self.pixels


def decode_frames(
    path: Path,
    percent: int,
    colour: tuple[int, int, int],
) -> tuple[tuple[GridView, ...], tuple[int, ...]]:
    """Fit master frames to the slider size and preserve their GIF durations.

    Args:
        path: Thumbnail PNG or grayscale master GIF.
        percent: Percentage of the panel used by the fitted preview.
        colour: RGB highlight colour for the shaded model.

    Returns:
        Centred RGBA frames and cumulative frame deadlines in milliseconds.
    """
    size = round(64 * percent / 100)
    frames: list[GridView] = []
    durations = []
    with Image.open(path) as source:
        if source.size != (64, 64):
            raise ValueError("Expected a 64x64 print preview")

        for frame in ImageSequence.Iterator(source):
            durations.append(max(1, int(frame.info.get("duration", 100))))
            image = (
                ImageOps.colorize(frame.convert("L"), (0, 0, 0), colour)
                if source.format == "GIF"
                else frame.convert("RGB")
            )
            canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 255))
            offset = (64 - size) // 2
            canvas.paste(
                image.resize((size, size), Image.Resampling.LANCZOS),
                (offset, offset),
            )
            frames.append(np.array(canvas))

    return tuple(frames), tuple(accumulate(durations))
