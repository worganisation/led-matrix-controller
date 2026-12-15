"""Display the incoming audio as a spectrum or a beat-driven scene."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from functools import partial
from json import dumps
from threading import Lock
from time import monotonic, time
from typing import TYPE_CHECKING, Annotated, ClassVar, Final

import numpy as np
from content.setting import ParameterSetting, S, TransitionableParameterSetting
from numpy.typing import NDArray  # ruff:ignore[typing-only-third-party-import]
from pydantic import BaseModel, Field, ValidationError
from scipy.fft import rfftfreq
from utils import const, hex_to_rgba
from utils.helpers import MAX_AUDIO_CHUNK_SIZE, AudioFrameBuffer, AudioStyle
from wg_utilities.loggers import get_streaming_logger

from .audio_motion import AudioMotion
from .audio_scenes import render_scene
from .audio_scenes.dancers import DEFAULT_GROOVINESS, load_dance_sheet
from .audio_scenes.london import load_traffic_sprites
from .audio_scenes.rave.looks import (
    DEFAULT_SHUFFLE_TIMEOUT,
    PRESETS,
    PRINTWORKS,
    Crowd,
    Lighting,
    Look,
    Palette,
    Preset,
    Rave,
    ShuffleMode,
    ShuffleSource,
    Stage,
    Venue,
    random_look,
)
from .dynamic_content import DynamicContent

if TYPE_CHECKING:
    from collections.abc import Generator

    from utils.mqtt import MqttClient


LOGGER = get_streaming_logger(__name__)
_RAVE_PARTS: Final = tuple(f"rave_{part}" for part in Look._fields)

HEX_CODE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^#?[0-9A-F]{6}(?:[0-9A-F]{2})?$",
    flags=re.IGNORECASE,
)


class TrackStatus(BaseModel):
    """An expiring playback fingerprint from the amplifier's media player."""

    track: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None
    expires: Annotated[float, Field(strict=True, allow_inf_nan=False)]


@dataclass(kw_only=True)
class _RaveControl(ParameterSetting[S]):
    """Serialise MQTT edits with automatic show changes."""

    instance: AudioVisualiser = field(init=False, repr=False)
    invoke_settings_callback: bool = True

    def subscribe(self, client: MqttClient) -> None:
        """Keep retained part snapshots from coming back as edits.

        Args:
            client: Controller connection used for commands and show snapshots.
        """
        if self.slug not in _RAVE_PARTS:
            super().subscribe(client)
            return

        client.add_topic_callback(
            self.mqtt_topic,
            partial(self.on_message, live_edit=True),
            no_local=True,
            retained_callback=self.on_message,
        )

    def on_message(self, raw_payload: S, *, live_edit: bool = False) -> None:
        """Apply a complete edit and preserve its order on the broker.

        Args:
            raw_payload: Decoded control command.
            live_edit: Whether this is a fresh part edit from another client.
        """
        with self.instance.rave_lock:
            previous = self.value
            ParameterSetting.on_message(self, raw_payload)

            if live_edit and self.value != previous:
                # A concurrent shuffle may have retained its snapshot after this edit arrived.
                self.mqtt_client.publish(self.mqtt_topic, dumps(self.value), retain=True)


@dataclass(kw_only=True, slots=True)
class AudioVisualiser(DynamicContent):
    """Visualise the audio from an incoming mic/aux feed."""

    IS_OPAQUE: ClassVar[bool] = True
    style: Annotated[AudioStyle, ParameterSetting(icon="mdi:waveform")] = (
        AudioStyle.SPECTRUM
    )
    _motion: AudioMotion = field(default_factory=AudioMotion, init=False, repr=False)
    _scene_frame: NDArray[np.int_] | None = field(default=None, init=False, repr=False)
    _rave: Rave = field(init=False, repr=False)
    rave_lock: Lock = field(default_factory=Lock, init=False, repr=False, compare=False)
    _track: TrackStatus | None = field(default=None, init=False, repr=False)

    alien_grooviness: Annotated[
        int,
        ParameterSetting(
            minimum=0,
            maximum=100,
            unit_of_measurement="%",
            display_mode="slider",
            icon="mdi:alien",
        ),
    ] = DEFAULT_GROOVINESS

    rave_preset: Annotated[
        Preset,
        _RaveControl(icon="mdi:music-box-multiple", retain_command=False),
    ] = field(init=False, default=Preset.PRINTWORKS)
    rave_venue: Annotated[
        Venue,
        _RaveControl(icon="mdi:warehouse"),
    ] = PRINTWORKS.venue
    rave_crowd: Annotated[
        Crowd,
        _RaveControl(icon="mdi:account-group", strict=False),
    ] = PRINTWORKS.crowd
    rave_stage: Annotated[
        Stage,
        _RaveControl(icon="mdi:theater"),
    ] = PRINTWORKS.stage
    rave_lighting: Annotated[
        Lighting,
        _RaveControl(icon="mdi:spotlight-beam"),
    ] = PRINTWORKS.lighting
    rave_palette: Annotated[
        Palette,
        _RaveControl(icon="mdi:palette"),
    ] = PRINTWORKS.palette
    rave_minimum_brightness: Annotated[
        int,
        _RaveControl(
            minimum=0,
            maximum=100,
            unit_of_measurement="%",
            display_mode="slider",
            icon="mdi:brightness-4",
        ),
    ] = 20
    rave_beat_intensity: Annotated[
        int,
        _RaveControl(
            minimum=0,
            maximum=100,
            unit_of_measurement="%",
            display_mode="slider",
            icon="mdi:pulse",
        ),
    ] = 100
    rave_shuffle: Annotated[
        ShuffleMode,
        _RaveControl(icon="mdi:shuffle", strict=False),
    ] = ShuffleMode.OFF
    rave_shuffle_source: Annotated[
        ShuffleSource,
        _RaveControl(icon="mdi:dice-multiple", invoke_settings_callback=False),
    ] = ShuffleSource.PRESETS
    rave_shuffle_timeout: Annotated[
        int,
        _RaveControl(
            minimum=0,
            maximum=120,
            unit_of_measurement="s",
            icon="mdi:timer-outline",
            invoke_settings_callback=False,
        ),
    ] = DEFAULT_SHUFFLE_TIMEOUT

    low_freq_x: Annotated[
        int,
        TransitionableParameterSetting(
            minimum=0,
            maximum=const.MATRIX_WIDTH - 1,
            transition_rate=0.05,
            icon="mdi:star-four-points-circle-outline",
            unit_of_measurement="",
            display_mode="slider",
            invoke_settings_callback=True,
        ),
    ] = 1
    """X coordinate of the lowest frequency in the grid."""

    low_freq_y: Annotated[
        int,
        TransitionableParameterSetting(
            minimum=0,
            maximum=const.MATRIX_HEIGHT - 1,
            transition_rate=0.05,
            icon="mdi:star-four-points-circle-outline",
            unit_of_measurement="",
            display_mode="slider",
            invoke_settings_callback=True,
        ),
    ] = 1
    """Y coordinate of the lowest frequency in the grid."""

    high_freq_x: Annotated[
        int,
        TransitionableParameterSetting(
            minimum=0,
            maximum=const.MATRIX_HEIGHT - 1,
            transition_rate=0.05,
            icon="mdi:star-four-points-circle",
            unit_of_measurement="",
            display_mode="slider",
            invoke_settings_callback=True,
        ),
    ] = const.MATRIX_WIDTH - 1
    """X coordinate of the highest frequency in the grid."""

    high_freq_y: Annotated[
        int,
        TransitionableParameterSetting(
            minimum=0,
            maximum=const.MATRIX_HEIGHT - 1,
            transition_rate=0.05,
            icon="mdi:star-four-points-circle",
            unit_of_measurement="",
            display_mode="slider",
            invoke_settings_callback=True,
        ),
    ] = const.MATRIX_HEIGHT - 1
    """Y coordinate of the highest frequency in the grid."""

    cutoff_frequency: Annotated[
        int,
        ParameterSetting(
            minimum=20,
            maximum=22000,
            icon="mdi:arrow-collapse-up",
            unit_of_measurement="Hz",
            display_mode="slider",
            invoke_settings_callback=True,
        ),
    ] = 5000

    colormap_length: Annotated[
        int,
        ParameterSetting(
            minimum=100,
            maximum=10000,
            icon="mdi:palette",
            unit_of_measurement="colors",
            display_mode="box",
            invoke_settings_callback=True,
        ),
    ] = 10000

    low_magnitude_hex_color: Annotated[
        str,
        ParameterSetting(
            invoke_settings_callback=True,
            icon="mdi:palette",
            validator=HEX_CODE_PATTERN.fullmatch,
        ),
    ] = "#0000FF80"

    high_magnitude_hex_color: Annotated[
        str,
        ParameterSetting(
            invoke_settings_callback=True,
            icon="mdi:palette",
            validator=HEX_CODE_PATTERN.fullmatch,
        ),
    ] = "#FF0000FF"

    _frequency_mapping: tuple[int, int, NDArray[np.int_]] = field(init=False, repr=False)

    @property
    def freq_bin_indices(self) -> NDArray[np.int_]:
        """Frequency indices for the current complete mapping."""
        return self._frequency_mapping[2]

    sample_rate: Annotated[
        int,
        ParameterSetting(
            minimum=1,
            maximum=100000,
            invoke_settings_callback=True,
            icon="mdi:sine-wave",
            unit_of_measurement="Hz",
        ),
    ] = 44100
    """Number of audio samples per second."""

    chunk_size: Annotated[
        int,
        ParameterSetting(
            minimum=1,
            maximum=MAX_AUDIO_CHUNK_SIZE,
            invoke_settings_callback=True,
            icon="mdi:table-split-cell",
            unit_of_measurement="",
        ),
    ] = 441
    """Number of audio samples per chunk.

    Set to 441 to allow for 100 FPS updates.
    """

    def __post_init__(self) -> None:
        """Prepare the visualiser and its artwork before matrix initialisation."""
        DynamicContent.__post_init__(self)

        # The matrix driver drops privileges to a user that cannot traverse /home/pi.
        load_dance_sheet()
        load_traffic_sprites()

        self._rave = Rave(
            self._look(),
            self.rave_minimum_brightness,
            self.rave_beat_intensity,
        )
        self.rave_preset = self._rave.look.preset
        self._rave.reset_shuffle(None)
        self.update_colormap()
        self.update_frequency_foci()

    def receive_track(self, payload: object) -> None:
        """Accept playback updates without changing the display or queuing content.

        Args:
            payload: Decoded MQTT track fingerprint and expiry time.
        """
        try:
            self._track = TrackStatus.model_validate(payload)
        except ValidationError:
            LOGGER.warning("Ignoring invalid audio track metadata")

    def _current_track(self) -> str | None:
        """Read the latest playback report while it is fresh.

        Returns:
            Track fingerprint or None when the source or feed is unavailable.
        """
        status = self._track
        return status.track if status is not None and status.expires > time() else None

    def _look(self) -> Look:
        """Snapshot the independently selected parts of the venue.

        Returns:
            The composition to render.
        """
        return Look(
            self.rave_venue,
            self.rave_crowd,
            self.rave_stage,
            self.rave_lighting,
            self.rave_palette,
        )

    def _apply_look(self, look: Look) -> None:
        """Install a complete show before publishing the changed parts.

        Args:
            look: Composition selected by the user or the shuffler.
        """
        self._rave.look = look
        self.rave_preset = look.preset
        for part, value in zip(_RAVE_PARTS, look, strict=True):
            if self.settings[part].value != value:
                self.update_setting(part, value)

    def _update_rave(self, slug: str) -> None:
        """Recall a complete show or identify a mix from its retained parts.

        Args:
            slug: Name of the changed Rave control.
        """
        if slug == "rave_preset":
            if self.rave_preset == Preset.CUSTOM:
                self.rave_preset = self._rave.look.preset
                return

            self._apply_look(
                random_look(self._rave.look)
                if self.rave_preset == Preset.RANDOM
                else PRESETS[self.rave_preset],
            )
            self._rave.reset_shuffle(self._current_track())

        elif slug in _RAVE_PARTS:
            # Recall publishes each constituent command after installing the whole look.
            if self.settings[slug].value != getattr(
                self._rave.look,
                slug.removeprefix("rave_"),
            ):
                self._rave.look = self._look()
                self.rave_preset = self._rave.look.preset
                self._rave.reset_shuffle(self._current_track())
                self.settings["rave_preset"].publish_state()

        elif slug == "rave_shuffle":
            self._rave.reset_shuffle(self._current_track())
        else:
            self._rave.minimum = self.rave_minimum_brightness
            self._rave.intensity = self.rave_beat_intensity

    def shuffle_rave_now(self) -> None:
        """Switch the active Rave scene immediately using the configured source."""
        with self.rave_lock:
            if not self.active or self.style is not AudioStyle.RAVE:
                return

            look = self._rave.shuffle_now(self.rave_shuffle_source, self._current_track())
            self._publish_shuffle(look)

    def _publish_shuffle(self, look: Look) -> None:
        """Install a manual or automatic shuffle and report it under the Rave lock.

        Args:
            look: Selected show to retain and display.
        """
        self._apply_look(look)
        preset = self.settings["rave_preset"]
        preset.publish_state()
        preset.matrix.publish_attributes()

    def _advance_scene(
        self,
        style: AudioStyle,
        audio: NDArray[np.float64],
        bin_hz: float,
        dt: float,
    ) -> None:
        """Follow the live audio and shuffle only during active Rave playback.

        Args:
            style: Active scene.
            audio: Latest normalised transform.
            bin_hz: Bin spacing in Hz.
            dt: Elapsed playback seconds.
        """
        previous_beat = self._motion.beat
        self._motion.advance(audio, bin_hz, dt)
        if style is not AudioStyle.RAVE:
            return

        with self.rave_lock:
            look = self._rave.advance(
                self._motion,
                dt,
                kick=previous_beat != self._motion.beat,
                shuffle=self.rave_shuffle,
                track=self._current_track(),
                source=self.rave_shuffle_source,
                timeout=self.rave_shuffle_timeout,
            )
            if look is not None:
                self._publish_shuffle(look)

    def _render_scene(self, style: AudioStyle) -> NDArray[np.int_]:
        """Snapshot the controls so edits can proceed while the frame is drawn.

        Args:
            style: Active audio scene.

        Returns:
            Opaque RGBA pixels for the matrix.
        """
        rave = self._rave
        if style is AudioStyle.RAVE:
            with self.rave_lock:
                rave = replace(self._rave)

        return render_scene(
            style,
            self._motion,
            rave,
            alien_grooviness=self.alien_grooviness,
        )

    def refresh_content(self) -> Generator[None, None, None]:
        """Consume the latest matching transform without waiting for capture.

        Yields:
            A tick after preparing the selected visualisation.
        """
        frames = None
        next_open = 0.0
        previous = monotonic()
        last_draw = -1.0
        configuration = None
        audio = np.empty(0, dtype=np.float64)
        try:
            while self.active:
                chunk_size, sample_rate, indices = self._frequency_mapping
                style = self.style
                fft_size = style.fft_size(chunk_size, sample_rate)
                if configuration != (style, chunk_size, sample_rate):
                    configuration = (style, chunk_size, sample_rate)
                    audio = np.zeros(fft_size // 2 + 1, dtype=np.float64)
                    hold_seconds = min(1.0, max(0.05, 2 * chunk_size / sample_rate))
                    last_draw = -1.0

                now = monotonic()
                if frames is None and now >= next_open:
                    try:
                        frames = AudioFrameBuffer(reader=True)
                    except (FileNotFoundError, PermissionError, BlockingIOError):
                        next_open = now + 0.25

                if frames is not None:
                    frames.read(audio, fft_size, sample_rate)

                if frames is None or now - frames.timestamp > hold_seconds:
                    audio.fill(0)

                if style is not AudioStyle.SPECTRUM:
                    self._advance_scene(
                        style,
                        audio,
                        sample_rate / fft_size,
                        now - previous,
                    )
                    if now - last_draw >= 1 / 40:
                        self._scene_frame = self._render_scene(style)
                        last_draw = now
                else:
                    self._scene_frame = None
                    audio_ints = np.clip(
                        audio * self.colormap_length,
                        0,
                        len(self.colormap) - 1,
                    ).astype(np.int_)
                    self.pixels[:, :] = audio_ints[indices]

                previous = now
                yield
        finally:
            if frames is not None:
                frames.close()

    def get_content(self) -> NDArray[np.int_]:
        """Return the last completed frame even during a concurrent style change.

        Returns:
            Scene pixels or the spectrum mapped through its chosen palette.
        """
        if self._scene_frame is not None:
            return self._scene_frame

        return DynamicContent.get_content(self)

    def setting_update_callback(self, update_setting: str | None = None) -> None:
        """Apply a setting to the affected renderer.

        Args:
            update_setting: Name of the setting that changed.
        """
        if update_setting and update_setting.startswith("rave_"):
            self._update_rave(update_setting)
        elif update_setting in {
            "low_magnitude_hex_color",
            "high_magnitude_hex_color",
            "colormap_length",
        }:
            self.update_colormap()
        elif update_setting in {
            "low_freq_x",
            "low_freq_y",
            "high_freq_x",
            "high_freq_y",
            "cutoff_frequency",
            "sample_rate",
            "chunk_size",
        }:
            self.update_frequency_foci()

    def update_colormap(self) -> None:
        """Update the colormap."""
        low_magnitude_color = hex_to_rgba(self.low_magnitude_hex_color)
        high_magnitude_color = hex_to_rgba(self.high_magnitude_hex_color)

        colors = {
            0: (0, 0, 0, 0),
            self.colormap_length // 150: (0, 0, 0, 0),
            self.colormap_length // 80: low_magnitude_color,
            self.colormap_length // 50: low_magnitude_color,
            self.colormap_length // 10: high_magnitude_color,
            self.colormap_length: high_magnitude_color,
        }

        LOGGER.debug("Colormap: %s", dumps(colors))

        gradient = []
        prev = None
        for index, color in colors.items():
            if prev is None:
                prev = (index, color)
                gradient.append(color)
                continue

            prev_index, prev_color = prev

            if (steps := index - prev_index) > 1:
                for i in range(steps):
                    r = int(prev_color[0] + (color[0] - prev_color[0]) * i / (steps - 1))
                    g = int(prev_color[1] + (color[1] - prev_color[1]) * i / (steps - 1))
                    b = int(prev_color[2] + (color[2] - prev_color[2]) * i / (steps - 1))
                    a = int(prev_color[3] + (color[3] - prev_color[3]) * i / (steps - 1))
                    gradient.append((r, g, b, a))

            prev = (index, color)

        self.colormap = np.array(gradient, dtype=np.uint8)

    def update_frequency_foci(self) -> None:
        """Update the location of the frequency foci on the visualisation."""
        x, y = np.meshgrid(np.arange(self.width), np.arange(self.height))

        # Compute distances from the lowest/highest frequency focal points
        dist_low = np.sqrt((x - self.high_freq_x) ** 2 + (y - self.high_freq_y) ** 2)
        dist_high = np.sqrt((x - self.low_freq_x) ** 2 + (y - self.low_freq_y) ** 2)

        # Combine distances to create a gradient
        total_distance = dist_low + dist_high

        # Normalize distances to range [0, 1]
        normalized_distances = np.divide(
            dist_high,
            total_distance,
            out=np.zeros_like(total_distance),
            where=total_distance != 0,
        )

        chunk_size, sample_rate = self.chunk_size, self.sample_rate
        freqs = rfftfreq(chunk_size, 1 / sample_rate)
        cutoff_idx = min(
            np.where(freqs <= self.cutoff_frequency)[0][-1],
            chunk_size // 2,
        )

        # Map normalized distances to frequency bin indices
        freq_bin_indices = (normalized_distances * cutoff_idx).astype(int)

        # Ensure indices are within valid range
        self._frequency_mapping = (
            chunk_size,
            sample_rate,
            np.clip(freq_bin_indices, 0, cutoff_idx),
        )
