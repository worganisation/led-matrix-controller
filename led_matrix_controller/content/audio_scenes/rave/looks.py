"""Rave compositions and music-driven lighting changes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum, auto
from math import exp
from secrets import choice
from typing import TYPE_CHECKING, Final, NamedTuple

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion


class Venue(StrEnum):
    """Architecture surrounding the stage."""

    PRESS_HALLS = auto()
    WAREHOUSE = auto()
    OUTDOOR_FESTIVAL = auto()
    CATHEDRAL = auto()
    THE_VOID = auto()


class Crowd(StrEnum):
    """People between the viewer and the stage."""

    PACKED = auto()
    HANDS_UP = auto()
    ON_SHOULDERS = auto()
    SPARSE = auto()
    HEART_HANDS = auto()
    FESTIVAL_FLAGS = auto()
    CROWD_SURFER = auto()
    GLOW_STICKS = auto()

    @classmethod
    def _missing_(cls, value: object) -> Crowd | None:
        """Restore the smallest crowd for a saved empty-floor command.

        Args:
            value: MQTT payload outside the current selector options.

        Returns:
            Sparse for the saved "none" value or None for an invalid command.
        """
        return cls.SPARSE if value == "none" else None


class Stage(StrEnum):
    """Backdrop behind the artist."""

    MONOLITH = auto()
    ECLIPSE = auto()
    LED_WALL = auto()
    LED_TOWERS = auto()
    BLINDER_BANKS = auto()
    GIANT_EYE = auto()
    DJ_BOOTH = auto()
    PYRAMID = auto()


class Lighting(StrEnum):
    """Choreography of the stage lights."""

    INDUSTRIAL = auto()
    HYPNOTIC = auto()
    LASER_TUNNEL = auto()
    EUPHORIC = auto()
    BLACKOUT = auto()
    AUTO = auto()


class Palette(StrEnum):
    """Colours for haze, stage lights and reflections."""

    INFERNO = auto()
    ULTRAVIOLET = auto()
    ICE_BLUE = auto()
    AMBER = auto()
    ACID_GREEN = auto()
    MONOCHROME = auto()
    SPECTRUM = auto()
    SUNSET = auto()
    MIDNIGHT = auto()


class Preset(StrEnum):
    """Named shows, a one-shot random choice and the custom mix indicator."""

    PRINTWORKS = auto()
    THE_RITUAL = auto()
    SUB_ZERO = auto()
    CLOSING_SET = auto()
    ALIEN_TRANSMISSION = auto()
    BERLIN_UNDERGROUND = auto()
    HEADLINER = auto()
    GOLDEN_HOUR = auto()
    AFTER_DARK = auto()
    BLOOD_MOON = auto()
    ICE_PALACE = auto()
    ACID_HOUSE = auto()
    DESERT_BLOOM = auto()
    WHITE_NOISE = auto()
    PRISM = auto()
    MIDNIGHT_MASS = auto()
    STARGAZER = auto()
    ONE_LOVE = auto()
    OPEN_AIR = auto()
    STAGE_DIVE = auto()
    AFTERGLOW = auto()
    POWER_SURGE = auto()
    FULL_BEAM = auto()
    RANDOM = auto()
    CUSTOM = auto()


class ShuffleMode(StrEnum):
    """Choose what cues a new show."""

    OFF = auto()
    TIMED = auto()
    TRACK_CHANGE = auto()
    AUTO = auto()

    @classmethod
    def _missing_(cls, value: object) -> ShuffleMode | None:
        """Interpret retained MQTT switch commands on the shuffle topic.

        Args:
            value: Decoded MQTT command outside the named modes.

        Returns:
            The matching mode for a boolean or None for an invalid command.
        """
        if isinstance(value, bool):
            return cls.TIMED if value else cls.OFF

        return None


class ShuffleSource(StrEnum):
    """Choose how to compose each automatic show."""

    PRESETS = auto()
    RANDOM = auto()
    MIXED = auto()


class Look(NamedTuple):
    """One coherent snapshot of the five independent controls."""

    venue: Venue
    crowd: Crowd
    stage: Stage
    lighting: Lighting
    palette: Palette

    @property
    def festival_sky(self) -> bool:
        """Identify the open-air skies that frame the festival stages.

        Returns:
            Whether the venue and colour scheme provide a painted skyline.
        """
        return self.venue is Venue.OUTDOOR_FESTIVAL and self.palette in {
            Palette.SUNSET,
            Palette.MIDNIGHT,
        }

    @property
    def preset(self) -> Preset:
        """Identify a recipe after an edit or retained settings replay.

        Returns:
            Matching show or Custom.
        """
        for key, look in PRESETS.items():
            if self == look or self == look._replace(lighting=Lighting.AUTO):
                return key

        return Preset.CUSTOM


PRINTWORKS: Final = Look(
    Venue.PRESS_HALLS,
    Crowd.PACKED,
    Stage.MONOLITH,
    Lighting.INDUSTRIAL,
    Palette.INFERNO,
)
PRESETS: Final = {
    Preset.PRINTWORKS: PRINTWORKS,
    Preset.THE_RITUAL: Look(
        Venue.CATHEDRAL,
        Crowd.ON_SHOULDERS,
        Stage.ECLIPSE,
        Lighting.HYPNOTIC,
        Palette.ULTRAVIOLET,
    ),
    Preset.SUB_ZERO: Look(
        Venue.WAREHOUSE,
        Crowd.HANDS_UP,
        Stage.LED_WALL,
        Lighting.LASER_TUNNEL,
        Palette.ICE_BLUE,
    ),
    Preset.CLOSING_SET: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.HANDS_UP,
        Stage.DJ_BOOTH,
        Lighting.EUPHORIC,
        Palette.AMBER,
    ),
    Preset.ALIEN_TRANSMISSION: Look(
        Venue.THE_VOID,
        Crowd.SPARSE,
        Stage.GIANT_EYE,
        Lighting.HYPNOTIC,
        Palette.ACID_GREEN,
    ),
    Preset.BERLIN_UNDERGROUND: Look(
        Venue.WAREHOUSE,
        Crowd.PACKED,
        Stage.DJ_BOOTH,
        Lighting.BLACKOUT,
        Palette.MONOCHROME,
    ),
    Preset.HEADLINER: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.ON_SHOULDERS,
        Stage.LED_WALL,
        Lighting.AUTO,
        Palette.SPECTRUM,
    ),
    Preset.GOLDEN_HOUR: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.HANDS_UP,
        Stage.PYRAMID,
        Lighting.EUPHORIC,
        Palette.SUNSET,
    ),
    Preset.AFTER_DARK: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.ON_SHOULDERS,
        Stage.PYRAMID,
        Lighting.LASER_TUNNEL,
        Palette.MIDNIGHT,
    ),
    Preset.BLOOD_MOON: Look(
        Venue.THE_VOID,
        Crowd.HANDS_UP,
        Stage.ECLIPSE,
        Lighting.BLACKOUT,
        Palette.INFERNO,
    ),
    Preset.ICE_PALACE: Look(
        Venue.CATHEDRAL,
        Crowd.SPARSE,
        Stage.MONOLITH,
        Lighting.HYPNOTIC,
        Palette.ICE_BLUE,
    ),
    Preset.ACID_HOUSE: Look(
        Venue.PRESS_HALLS,
        Crowd.ON_SHOULDERS,
        Stage.LED_WALL,
        Lighting.LASER_TUNNEL,
        Palette.ACID_GREEN,
    ),
    Preset.DESERT_BLOOM: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.SPARSE,
        Stage.DJ_BOOTH,
        Lighting.HYPNOTIC,
        Palette.SUNSET,
    ),
    Preset.WHITE_NOISE: Look(
        Venue.WAREHOUSE,
        Crowd.SPARSE,
        Stage.GIANT_EYE,
        Lighting.BLACKOUT,
        Palette.MONOCHROME,
    ),
    Preset.PRISM: Look(
        Venue.WAREHOUSE,
        Crowd.PACKED,
        Stage.PYRAMID,
        Lighting.INDUSTRIAL,
        Palette.SPECTRUM,
    ),
    Preset.MIDNIGHT_MASS: Look(
        Venue.CATHEDRAL,
        Crowd.HANDS_UP,
        Stage.LED_WALL,
        Lighting.EUPHORIC,
        Palette.ULTRAVIOLET,
    ),
    Preset.STARGAZER: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.PACKED,
        Stage.GIANT_EYE,
        Lighting.HYPNOTIC,
        Palette.MIDNIGHT,
    ),
    Preset.ONE_LOVE: Look(
        Venue.PRESS_HALLS,
        Crowd.HEART_HANDS,
        Stage.MONOLITH,
        Lighting.EUPHORIC,
        Palette.INFERNO,
    ),
    Preset.OPEN_AIR: Look(
        Venue.OUTDOOR_FESTIVAL,
        Crowd.FESTIVAL_FLAGS,
        Stage.MONOLITH,
        Lighting.HYPNOTIC,
        Palette.MIDNIGHT,
    ),
    Preset.STAGE_DIVE: Look(
        Venue.PRESS_HALLS,
        Crowd.CROWD_SURFER,
        Stage.MONOLITH,
        Lighting.INDUSTRIAL,
        Palette.AMBER,
    ),
    Preset.AFTERGLOW: Look(
        Venue.THE_VOID,
        Crowd.GLOW_STICKS,
        Stage.ECLIPSE,
        Lighting.INDUSTRIAL,
        Palette.ACID_GREEN,
    ),
    Preset.POWER_SURGE: Look(
        Venue.WAREHOUSE,
        Crowd.PACKED,
        Stage.LED_TOWERS,
        Lighting.INDUSTRIAL,
        Palette.INFERNO,
    ),
    Preset.FULL_BEAM: Look(
        Venue.PRESS_HALLS,
        Crowd.HANDS_UP,
        Stage.BLINDER_BANKS,
        Lighting.HYPNOTIC,
        Palette.AMBER,
    ),
}


def random_look(current: Look) -> Look:
    """Pick an independent combination with a different colour scheme.

    Args:
        current: Show to vary.

    Returns:
        Five choices suitable for replay as individual retained controls.
    """
    return Look(
        choice(tuple(Venue)),
        choice(tuple(Crowd)),
        choice(tuple(Stage)),
        choice(tuple(Lighting)),
        choice([p for p in Palette if p != current.palette]),
    )


DEFAULT_SHUFFLE_TIMEOUT: Final = 2
_SHUFFLE_SECONDS: Final = 180
_LOW: Final = 0.16
_HIGH: Final = 0.41
_PEAK: Final = 0.64
_FIREWORK_KICK: Final = 0.78
_FIREWORK_INTERVAL: Final = 8


@dataclass(slots=True)
class Rave:
    """Keep one lighting desk per visualiser across queue interruptions."""

    look: Look = PRINTWORKS
    minimum: int = 20
    intensity: int = 100
    played: float = 0
    kick_wait: float | None = None
    last_track: str | None = None
    keep_auto_lighting: bool = False
    energy: float = 0
    automatic: Lighting = Lighting.HYPNOTIC
    firework_at: float = -_FIREWORK_INTERVAL

    def reset_shuffle(self, track: str | None) -> None:
        """Start from the user's lighting choice and cancel any pending change.

        Args:
            track: Current playback fingerprint, if available.
        """
        self.keep_auto_lighting = self.look.lighting is Lighting.AUTO
        self._reset_cue(track)

    def _reset_cue(self, track: str | None) -> None:
        """Start counting from the current track and clear any wait for a kick.

        Args:
            track: Current playback fingerprint, if available.
        """
        self.played = 0
        self.kick_wait = None
        self.last_track = track

    def _shuffle_due(
        self,
        mode: ShuffleMode,
        track: str | None,
        dt: float,
    ) -> bool:
        """Measure elapsed playback or compare the latest song with the current show.

        Args:
            mode: Selected shuffle trigger.
            track: Fresh fingerprint of the playing song, if known.
            dt: Seconds of active Rave playback.

        Returns:
            Whether a shuffle cue is active.
        """
        if mode is ShuffleMode.OFF:
            return False

        if mode is not ShuffleMode.TIMED and track is not None:
            self.played = 0
            if self.last_track is None:
                self.last_track = track

            return track != self.last_track

        if mode is ShuffleMode.TRACK_CHANGE:
            return False

        self.played += dt
        return self.played >= _SHUFFLE_SECONDS

    def shuffle_now(self, source: ShuffleSource, track: str | None) -> Look:
        """Consume the current cue and choose a show with the user's lighting preference.

        Args:
            source: Pool of shows to draw from.
            track: Current playback fingerprint, if available.

        Returns:
            A different preset or a freshly generated combination.
        """
        self._reset_cue(track)

        if source is ShuffleSource.MIXED:
            source = choice((ShuffleSource.PRESETS, ShuffleSource.RANDOM))

        if source is ShuffleSource.RANDOM:
            look = random_look(self.look)
        else:
            current = self.look.preset
            look = choice([show for key, show in PRESETS.items() if key != current])

        return look._replace(lighting=Lighting.AUTO) if self.keep_auto_lighting else look

    def advance(
        self,
        motion: AudioMotion,
        dt: float,
        *,
        kick: bool,
        shuffle: ShuffleMode,
        track: str | None,
        source: ShuffleSource = ShuffleSource.PRESETS,
        timeout: int = DEFAULT_SHUFFLE_TIMEOUT,
    ) -> Look | None:
        """Follow the mix and switch on the first kick or when the wait expires.

        Args:
            motion: Current band envelopes.
            dt: Seconds of active Rave playback.
            kick: Whether this tick detected a new kick.
            shuffle: Selected trigger for changing shows.
            track: Fresh fingerprint of the playing song, if known.
            source: How to choose the next show.
            timeout: Maximum seconds of active playback to wait for a kick.

        Returns:
            The new show, or None while the current show continues.
        """
        target = 0.47 * motion.bass + 0.36 * motion.mids + 0.17 * motion.treble
        self.energy += (target - self.energy) * (1 - exp(-dt / 0.7))
        if self.energy < _LOW:
            self.automatic = Lighting.HYPNOTIC
        elif kick and motion.beat % 4 == 0:
            if self.energy >= _PEAK:
                self.automatic = Lighting.EUPHORIC
            elif self.energy >= _HIGH:
                self.automatic = Lighting.LASER_TUNNEL
            else:
                self.automatic = Lighting.INDUSTRIAL

        next_show = None
        if self._shuffle_due(shuffle, track, dt):
            self.kick_wait = 0.0 if self.kick_wait is None else self.kick_wait + dt
            if kick or self.kick_wait >= timeout:
                next_show = self.shuffle_now(source, track)
        else:
            self.kick_wait = None

        if not kick:
            return next_show

        show = next_show or self.look
        drop = motion.kick >= _FIREWORK_KICK and (
            self.energy < _HIGH or motion.beat % 16 == 1
        )
        if (
            show.festival_sky
            and show.palette is Palette.MIDNIGHT
            and self.intensity
            and drop
            and motion.elapsed - self.firework_at >= _FIREWORK_INTERVAL
        ):
            self.firework_at = motion.elapsed

        return next_show
