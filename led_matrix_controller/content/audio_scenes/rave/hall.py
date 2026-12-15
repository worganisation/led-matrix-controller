"""Native light fields for the stage, architecture and moving fixtures."""

# ruff: noqa: PLR2004 -- Comparisons in these masks place artwork at 64x64 pixel coordinates.
from __future__ import annotations

from functools import cache
from math import sin
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from .looks import Lighting, Stage, Venue

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion
    from numpy.typing import NDArray


class Hall(NamedTuple):
    """Rear wall, foreground transmittance and independently lit fixtures."""

    back: NDArray[np.float32]
    transmission: NDArray[np.float32]
    fixtures: NDArray[np.float32]


Y, X = np.indices((64, 64), dtype=np.float32)
DX = X - 31.5
D = np.abs(DX)
RADIUS = np.hypot(DX, Y - 19.5)
_ANGLE = np.arctan2(Y - 19.5, DX)
_FOG = (
    1
    + 0.085 * np.sin(X * 0.34 + Y * 0.43)
    + 0.05 * np.sin(X * 0.61 - Y * 0.25)
    + 0.028 * np.cos(X * 1.13 + Y * 0.87)
)


def _glow(x: float, y: float, width: float, height: float) -> NDArray[np.float32]:
    """Diffuse a light source through the haze.

    Args:
        x: Horizontal distance from the centre, mirrored on either side.
        y: Height in panel rows.
        width: Horizontal spread.
        height: Vertical spread.

    Returns:
        Relative irradiance at each pixel.
    """
    falloff: NDArray[np.float32] = np.exp(
        -(((D - x) / width) ** 2) - ((Y - y) / height) ** 2,
    )
    return falloff


def _bar(
    x: float,
    y: float,
    end_x: float,
    end_y: float,
    width: float,
    end_width: float,
) -> NDArray[np.float32]:
    """Project a pair of bars towards the vanishing point.

    Args:
        x: Near distance from the aisle.
        y: Near row.
        end_x: Far distance from the aisle.
        end_y: Far row.
        width: Apparent width in the foreground.
        end_width: Apparent width at the far end.

    Returns:
        Pixel coverage including partially lit edges.
    """
    dx, dy = end_x - x, end_y - y
    t = np.clip(((D - x) * dx + (Y - y) * dy) / (dx * dx + dy * dy), 0, 1)
    distance = np.hypot(D - x - dx * t, Y - y - dy * t)
    coverage: NDArray[np.float32] = (
        0.55 + 0.5 * (width + (end_width - width) * t) - distance
    ).clip(0, 1)
    return coverage


def _balconies(hall: Hall) -> None:
    """Draw the crowd above the floor on the two converging side rails.

    Args:
        hall: Venue under construction.
    """
    rail = 23 + (31.5 - D) * 0.77
    side = D > 9
    height = 1 + (D - 9) * (0.21 + 0.06 * np.sin(X * 1.7))
    hall.back[side & (rail - height <= Y)] = 7
    hall.back[side & (abs(Y - rail) < 0.58)] = 82
    hall.back[side & (abs(Y - rail - 3) < 0.62)] = 32
    hall.back[side & (rail < Y) & (X % 6 == 1)] = 4


def _press_halls(hall: Hall) -> None:
    """Suspend the four rows of segmented lighting banks above the main hall.

    Args:
        hall: Venue under construction.
    """
    hall.back[:] += 62 * _glow(0, 17, 29, 26)
    hall.back[D > 19 + Y * 0.22] *= 0.22
    _balconies(hall)
    for x, y, ex, ey, w in (
        (5, -2, 2, 14, 3.6),
        (15, 5, 9, 22, 3.6),
        (2, 17, 1, 26, 2.1),
        (8, 24, 5, 32, 2.1),
    ):
        metal = _bar(x, y, ex, ey, w, w * 0.54)
        if y > 0:
            hall.transmission[:] *= 1 - 0.77 * _bar(x, -1, x, y, 0.52, 0.52)

        hall.transmission[:] *= 1 - 0.965 * metal
        for row in range(y + 1, ey, 3):
            if row >= 0:
                offset = round(x + (ex - x) * (row - y) / (ey - y))
                hall.fixtures[row, 31 - offset] = hall.fixtures[row, 32 + offset] = 1


def _warehouse(hall: Hall) -> None:
    """Build an industrial tunnel with foreshortened girders.

    Args:
        hall: Venue under construction.
    """
    _balconies(hall)
    for off in (6, 10, 16, 24, 32):
        h = 33 - off * 1.1
        hall.back[(off > D) & (abs(Y - h) < 0.75)] = 4
        hall.back[(abs(D - off) < 0.85) & (h <= Y) & (Y < 38)] = 5
        hall.back[:] *= 1 - 0.8 * _bar(off, h + off * 0.54, off * 0.63, h, 1.5, 1.1)
        hall.fixtures[:] += _glow(off - 1, h + 2, 1.05, 1.35)

    for x in (10, 20, 30):
        hall.back[:] *= 1 - 0.8 * _bar(x, -1, x * 0.18, 29, 2, 0.85)


def _cathedral(hall: Hall) -> None:
    """Frame the stage with receding pointed arches and vertical windows.

    Args:
        hall: Venue under construction.
    """
    for radius in (19, 24, 30):
        arch = 27 - np.sqrt(
            np.maximum(0, (radius * 1.24) ** 2 - (D + 0.24 * radius) ** 2),
        )
        distance = np.where(Y < 27, abs(Y - arch), abs(D - radius))
        span = (radius + 1 >= D) & (Y < 42)
        hall.back[span & (distance < 1.7)] = 4
        hall.back[span & (distance < 0.55)] = 37
        column = (abs(D - radius + 2) < 0.78) & (Y >= 24) & (Y < 36)
        hall.back[column] = 116
        hall.fixtures[:] += _glow(radius - 2, 23, 0.87, 2)

    hall.back[D > 29] *= 0.24


@cache
def hall_for(venue: Venue) -> Hall:
    """Prepare one set of static, palette-independent venue layers.

    Args:
        venue: Architecture to project.

    Returns:
        Shared lighting masks for this venue.
    """
    back = 7 + 94 * _glow(0, 35, 26, 26)
    hall = Hall(back, np.ones_like(D), np.zeros_like(D))
    if venue is Venue.PRESS_HALLS:
        _press_halls(hall)
    elif venue is Venue.WAREHOUSE:
        _warehouse(hall)
    elif venue is Venue.CATHEDRAL:
        _cathedral(hall)
    else:
        stars = (X * 7 + Y * 19 + X * Y * 11) % 157 < 2
        back[:] = 3 + 78 * _glow(0, 38, 25, 16)
        hall.fixtures[stars] = 0.55
        if venue is Venue.OUTDOOR_FESTIVAL:
            back[:] += 56 * _glow(0, 29, 64, 10)
            back[31 + 2 * np.sin(0.4 * X) + 2 * np.sin(0.91 * X) < Y] = 8
            for x in (20, 28):
                back[(abs(D - x) < 1.5) & (Y > 13) & (Y < 41)] = 6
                hall.fixtures[:] += _glow(x, 13, 1.25, 1.1)

            garland = 11 + 4 * np.cos(D * 0.15)
            hall.fixtures[(abs(Y - garland) < 0.6) & (X % 3 == 0)] = 0.95
        else:
            back[:] += (
                22 * (0.5 + 0.5 * np.cos(0.89 * RADIUS + 0.35 * np.sin(_ANGLE * 5))) ** 6
            )

    back[Y >= 44] = 8
    return hall


_STAGE = _glow(0, 39, 16, 5)
_WINGS = _glow(18, 39, 12, 6)
_ECLIPSE = 144 * np.exp(-abs(RADIUS - 12.6) / 4.3) + 171 * np.clip(
    1.4 - abs(RADIUS - 12.6),
    0,
    1,
)
_MONOLITH = (
    np.where((D < 6) & (Y >= 15) & (Y < 45), 156, 0).astype(np.float32)
    + _glow(0, 34, 11, 20) * 48
)
_BLINDERS = sum(
    (_glow(offset, 38, 3, 4) for offset in (3, 10, 17, 24)),
    start=np.zeros_like(D),
)
_FAN = sum(
    (
        _bar(4, 36, x, y, 0.8, 4.7)
        for x, y in ((7, -5), (22, -6), (38, 4), (39, 17), (42, 27))
    ),
    start=np.zeros_like(D),
)
_RAYS = sum(
    (
        _bar(8, 33, x, y, 0.42, 4.8)
        for x, y in ((5, 8), (13, 1), (21, 0), (31, 11), (39, 15))
    ),
    start=np.zeros_like(D),
)
_ROW = np.maximum(0, Y - 8)
_FIXTURES = (Y >= 8) & (Y < 42)
_BOOTH = (
    ((Y >= 41) & (Y < 45) & (D < 6))
    | ((Y >= 39) & (Y <= 41) & (D < 1.8))
    | ((Y == 38) & (D < 1))
    | ((Y >= 40) & (Y < 45) & (D > 7) & (D < 9))
)


# Give the quieter high frequencies enough range to light the outer fixtures.
_GAIN = np.linspace(1, 1.7, 10, dtype=np.float32)

# The screen sits inside a truss with a flown speaker stack at either end.
_TRUSS = (
    ((D < 25) & ((Y == 12) | (Y == 15)))
    | ((D < 21) & (Y > 12) & (Y < 15) & ((X + Y) % 5 == 0))
    | ((D >= 18) & (D < 20) & (Y >= 12) & (Y <= 42))
    | ((D > 22) & (D < 23) & (Y >= 15) & (Y < 20))
)
_SPEAKERS = (D >= 21) & (D < 25) & (Y >= 20) & (Y < 31)
_GRILLES = _SPEAKERS & (Y % 3 == 0)
_SCREEN = (slice(17, 41), slice(14, 50))
_WALL = _TRUSS | _SPEAKERS
_WALL[16:42, 14:50] = True
_BAND_X = np.linspace(15, 48, _GAIN.size)

# Narrower faces and lower tops converge on the booth in the distance.
_TOWER = np.searchsorted([9, 14, 20], D)
_OFFSET = D - np.array([5, 9, 14, 20], np.float32)[_TOWER]
_TOP = np.array([29, 24, 19, 14], np.float32)[_TOWER] - np.floor(_OFFSET * 0.48)
_TOWERS = (D >= 5) & (D < 27) & (Y >= _TOP - 1) & (Y <= 42)
_FACES = _TOWERS & (Y >= _TOP) & (Y <= 40) & (np.array([8, 13, 19, 25])[_TOWER] > D)
_TOWER_HEIGHT = (41 - Y[_FACES]) / (41 - _TOP[_FACES])
_TOWER_PAIR = _TOWER[_FACES]

# Two banks of twelve lamps face slightly inwards. The outer lenses are closer.
_BANKS = (D >= 7) & (D < 25) & (Y >= 24 - 0.34 * (D - 7)) & (Y <= 42)
_LENS_X = (D[_BANKS] - 7) / 6
_LENS_Y = (40.5 - Y[_BANKS]) * 4 / (17 + 2 * np.floor(_LENS_X))
_LENS_R = np.hypot(_LENS_X % 1 - 0.5, _LENS_Y % 1 - 0.5)
_LENS = np.clip(2.15 - _LENS_R * 4.75, 0, 1) * (_LENS_Y >= 0)
_LAMP_ROW = np.floor(_LENS_Y).clip(0, 3)
_LAMP_COL = np.where(
    X[_BANKS] < 32,
    2 - np.floor(_LENS_X),
    3 + np.floor(_LENS_X),
).astype(np.intp)

EQUALISER_MASKS = {
    Stage.LED_WALL: _WALL,
    Stage.LED_TOWERS: _TOWERS,
    Stage.BLINDER_BANKS: _BANKS,
}
_SPILL = _glow(15, 23, 14, 16) + 0.45 * _glow(0, 13, 22, 9)


def _blinder_banks(
    light: NDArray[np.float32],
    levels: NDArray[np.float32],
    peaks: NDArray[np.float32],
) -> None:
    """Light each bank from the floor up, leaving a warm filament on release.

    Args:
        light: Stage with the dark lamp housings in place.
        levels: Band envelopes for the bright cores.
        peaks: Slower falling peaks for the afterglow.
    """
    groups = [0, 1, 3, 5, 7, 9]
    current = np.maximum.reduceat(levels, groups)[_LAMP_COL]
    warmth = np.maximum.reduceat(peaks, groups)[_LAMP_COL]
    flare = np.clip(4 * current - _LAMP_ROW, 0, 1)
    ember = np.clip(4 * warmth - _LAMP_ROW, 0, 1)
    light[_BANKS] += _LENS * (58 + 278 * flare + 56 * ember) + 18 * flare


def _equaliser(
    light: NDArray[np.float32],
    stage: Stage,
    motion: AudioMotion,
    power: float,
) -> None:
    """Light the fixed structures from the live spectrum and backlight the DJ.

    Args:
        light: Venue and moving beams behind the stage.
        stage: Spectrum-driven set fitted around the booth.
        motion: Band envelopes and held peaks.
        power: Fraction of the audio response to apply.
    """
    levels = np.array([band.level for band in motion.bands], np.float32)
    peaks = np.array([band.peak for band in motion.bands], np.float32)
    levels = np.minimum(1, (0.76 * levels + 0.24 * peaks) * _GAIN) * power
    light += _SPILL * (42 + 73 * levels.mean()) + _STAGE * (60 + 92 * levels[0])
    mask = EQUALISER_MASKS[stage]
    light[mask] = 7 + 0.045 * light[mask]

    if stage is Stage.LED_WALL:
        # Interpolate across the ten bands so the screen shows one continuous ridge.
        ridge = 38 - 20 * np.interp(X[_SCREEN][0], _BAND_X, levels)
        depth = Y[_SCREEN] - ridge
        bloom = 211 * np.exp(-abs(depth) / 3.5)
        light[_SCREEN] += 16 + 92 * np.clip(1 + depth, 0, 1) + bloom
        light[_GRILLES] += 34
    elif stage is Stage.LED_TOWERS:
        pairs = np.maximum.reduceat(levels, [0, 2, 4, 7])
        edge = 0.18 + 0.82 * pairs[_TOWER_PAIR]
        fill = np.clip((edge - _TOWER_HEIGHT) * 12 + 0.8, 0, 1)
        light[_FACES] += 45 + fill * (55 + 201 * _TOWER_HEIGHT / edge)
    else:
        _blinder_banks(light, levels, np.minimum(1, peaks * _GAIN) * power)


def _rig(
    light: NDArray[np.float32],
    rig: Lighting,
    motion: AudioMotion,
    power: float,
) -> None:
    """Move the selected bank of lights through the smoke.

    Args:
        light: Venue illumination to update.
        rig: Effective choreography.
        motion: Band envelopes and clocks.
        power: Selected beat strength.
    """
    phase = motion.flow * 1.3
    lift = power * motion.bounce
    if rig is Lighting.INDUSTRIAL:
        light += 52 * _WINGS + _FAN * (7 + 16 * lift)
        light += _STAGE * (26 + 26 * lift)
    elif rig is Lighting.HYPNOTIC:
        light += _RAYS * (31 + 19 * lift) + _STAGE * 89
        light += 45 * np.maximum(
            0,
            1 - abs(D - 9 - (31 - Y) * (0.44 + 0.28 * sin(phase))) * 0.37,
        )
    elif rig is Lighting.LASER_TUNNEL:
        light += _FAN * (58 + 46 * lift) + _STAGE * 95
        slope = 0.52 + 0.19 * sin(phase) + lift * 0.11
        fan = abs((D - 4) - (36 - Y) * slope)
        light += (
            (1.0 - np.minimum(1, abs(fan % 8 - 4) * 1.27)) * (97 + 83 * lift) * (Y < 36)
        )
    elif rig is Lighting.EUPHORIC:
        spread = 0.34 * sin(phase * 0.64) + 0.17 * power * motion.swing
        distance = abs((X + _ROW * spread) % 8 - 4)
        light += (
            np.maximum(0, 1 - distance / (0.9 + 0.096 * _ROW))
            * _FIXTURES
            * (132 + 86 * lift)
        )
        light += _BLINDERS * (74 + 78 * lift) + _STAGE * 76
    else:
        light += (_BLINDERS * 124 + _FAN * 56 + _WINGS * 97) * power * motion.kick


def _stage(
    light: NDArray[np.float32],
    stage: Stage,
    motion: AudioMotion,
    power: float,
) -> None:
    """Render the selected centrepiece behind the performer.

    Args:
        light: Lit hall.
        stage: Backdrop.
        motion: Live audio and animation clock.
        power: Selected beat strength.
    """
    bass = motion.bass * power
    if stage is Stage.MONOLITH:
        light += _MONOLITH * (0.66 + 0.25 * bass)
    elif stage is Stage.ECLIPSE:
        light += _ECLIPSE * (0.8 + 0.42 * bass)
        light[11.7 - 0.52 * bass > RADIUS] = 5
    elif stage in EQUALISER_MASKS:
        _equaliser(light, stage, motion, power)
    elif stage is Stage.GIANT_EYE:
        height = 5 + 5 * bass + 2 * motion.kick * power
        opening = abs(Y - 22) < height * (1 - (DX / 19) ** 2)
        iris = np.hypot(DX - 3 * sin(motion.flow), Y - 22)
        light += _ECLIPSE * 0.29
        light[opening] = 246
        light[opening & (iris < height)] = 127
        light[opening & (iris < height - 1.5)] = 77
        light[opening & (abs(DX - 3 * sin(motion.flow)) < 1.6)] = 3
    else:
        light += _WINGS * 64 + _STAGE * 72


def illuminate(
    hall: Hall,
    stage: Stage,
    rig: Lighting,
    motion: AudioMotion,
    power: float,
) -> NDArray[np.float32]:
    """Combine lighting in depth order before applying the colour palette.

    Args:
        hall: Cached venue layers.
        stage: Selected centrepiece.
        rig: Effective lighting rig.
        motion: Current audio and time.
        power: Beat intensity from zero to one.

    Returns:
        Light levels for the palette lookup.
    """
    light = hall.back.copy()
    _rig(light, rig, motion, power)
    _stage(light, stage, motion, power)

    light *= hall.transmission
    light *= _FOG + 0.06 * np.sin(DX * 0.22 + Y * 0.4 + motion.flow)
    lamps = 1 + np.sin(Y[:, 0] * 0.68 - motion.flow * 4)
    wings = _WINGS * (55 + 69 * power * motion.kick)
    fixtures = hall.fixtures * (52 + lamps[:, None] * (32 + 66 * power * motion.treble))
    if (mask := EQUALISER_MASKS.get(stage)) is not None:
        wings[mask] = 0
        fixtures[mask] = 0

    light += wings
    light += fixtures
    light[_BOOTH] = 14
    light[41, 29:35:4] = 90 + 145 * power * motion.treble
    return light
