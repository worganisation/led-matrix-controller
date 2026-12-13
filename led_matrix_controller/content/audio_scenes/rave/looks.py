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
    NONE = auto()


class Stage(StrEnum):
    """Backdrop behind the artist."""

    MONOLITH = auto()
    ECLIPSE = auto()
    LED_WALL = auto()
    GIANT_EYE = auto()
    DJ_BOOTH = auto()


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


class Preset(StrEnum):
    """Named shows, a one-shot random choice and the custom mix indicator."""

    PRINTWORKS = auto()
    THE_RITUAL = auto()
    SUB_ZERO = auto()
    CLOSING_SET = auto()
    ALIEN_TRANSMISSION = auto()
    BERLIN_UNDERGROUND = auto()
    HEADLINER = auto()
    RANDOM = auto()
    CUSTOM = auto()


class Look(NamedTuple):
    """One coherent snapshot of the five independent controls."""

    venue: Venue
    crowd: Crowd
    stage: Stage
    lighting: Lighting
    palette: Palette

    @property
    def preset(self) -> Preset:
        """Identify a recipe after an edit or retained settings replay.

        Returns:
            Matching show or Custom.
        """
        return next((key for key, look in PRESETS.items() if self == look), Preset.CUSTOM)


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


_SHUFFLE_SECONDS: Final = 180
_LOW: Final = 0.16
_HIGH: Final = 0.41
_PEAK: Final = 0.64


@dataclass(slots=True)
class Rave:
    """Keep one lighting desk per visualiser across queue interruptions."""

    look: Look = PRINTWORKS
    minimum: int = 20
    intensity: int = 100
    played: float = 0
    energy: float = 0
    automatic: Lighting = Lighting.HYPNOTIC

    def advance(
        self,
        motion: AudioMotion,
        dt: float,
        *,
        kick: bool,
        shuffle: bool,
    ) -> Preset | None:
        """Follow the mix and change shows only on a fresh kick.

        Args:
            motion: Current band envelopes.
            dt: Seconds of active Rave playback.
            kick: Whether this tick detected a new kick.
            shuffle: Whether to rotate through named shows.

        Returns:
            A different named preset when a shuffle is due.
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

        if shuffle:
            self.played += dt
            if kick and self.played >= _SHUFFLE_SECONDS:
                self.played = 0
                return choice([
                    preset for preset, look in PRESETS.items() if look != self.look
                ])

        return None
