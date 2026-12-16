"""Native festival scenery, moving flags and music-triggered fireworks."""

# ruff: noqa: PLR2004 -- Coordinates and colour stops describe the 64 by 64 artwork.
from __future__ import annotations

from functools import cache, lru_cache
from math import exp, sin, tau
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw

from .hall import EQUALISER_MASKS, D, X, Y
from .looks import Lighting, Palette, Stage

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion
    from numpy.typing import NDArray

    from .looks import Rave


@cache
def _sky(*, night: bool) -> NDArray[np.float32]:
    """Paint distant hills, tents and a starry or sunset sky once per colour scheme.

    Args:
        night: Use the Midnight sky.

    Returns:
        Static background in RGB order.
    """
    stops = (
        ("050720", "10104b", "19176d", "58239c", "db3cb3", "110939")
        if night
        else ("26185c", "763f9e", "f35c87", "ff9055", "ffdc70", "3a123d")
    )
    gradient = np.array([list(bytes.fromhex(stop)) for stop in stops])
    sky = np.empty((64, 64, 3), np.float32)
    for channel in range(3):
        sky[:, :, channel] = np.interp(Y, [0, 10, 18, 25, 31, 49], gradient[:, channel])

    if not night:
        radius = np.hypot(X - 10, Y - 23)
        sky += np.exp(-((radius / 12) ** 2))[..., None] * np.array(
            [32, 52, 10],
            np.float32,
        )
        sky[radius < 6.7] = (255, 250, 163)
        for x, y, width in (
            (8, 15, 7),
            (9, 16, 13),
            (24, 11, 5),
            (42, 7, 10),
            (56, 18, 8),
            (2, 23, 6),
            (19, 25, 11),
            (48, 15, 13),
        ):
            sky[y, x : x + width] += (20, 12, 2) if y < 18 else (0, -38, -28)

    rng = np.random.default_rng(3)
    for x, y in rng.integers(
        (0, 0),
        (64, 19 if night else 10),
        size=(32 if night else 14, 2),
    ):
        sky[y, x] += rng.uniform(0.35, 1) * np.array([110, 96, 121])

    sky[29 + np.sin(X * 0.21) * 1.7 + np.cos(X * 0.38) * 1.4 <= Y] = (
        (45, 19, 88) if night else (146, 48, 82)
    )
    sky[32 + np.sin(X * 0.26) * 1.7 + rng.random((1, 64)) * 2.4 <= Y] = (
        (20, 11, 48) if night else (65, 18, 61)
    )

    image = Image.fromarray(sky.clip(0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for x in (1, 8, 16, 48, 55, 62):
        top = 30 + x % 3
        draw.polygon(
            [(x - 4, 36), (x, top), (x + 4, 36)],
            "#8a72c7" if night else "#e69e7b",
        )
        draw.polygon([(x, top), (x + 4, 36), (x, 36)], "#463478" if night else "#6c366c")
        draw.line((x, top, x, 29), "#231032")
        draw.point((x + 1, 29), "#ffd656")

    draw.rectangle((0, 36, 63, 63), "#100a23")
    return np.asarray(image, dtype=np.float32)


def _pyramid() -> NDArray[np.uint8]:
    """Draw the speaker towers, triangular truss, lighting strips and DJ.

    Returns:
        Palette indices with zero outside the stage.
    """
    image = Image.new("L", (64, 64))
    draw = ImageDraw.Draw(image)
    shell, line, accent, lamp, white = 16, 77, 151, 246, 255
    for x in (13, 50):
        draw.rectangle((x - 2, 24, x + 2, 41), shell)
        draw.line((x, 21, x, 24), shell)
        draw.point((x, 20), white)
        draw.line((x - 2, 25, x + 2, 25), accent)
        draw.line((x - 2, 37, x + 2, 37), lamp)
        for y in (27, 29, 31, 33, 35):
            draw.line((x - 1, y, x + 1, y), line)

    draw.polygon(
        [(10, 32), (31, 15), (32, 15), (53, 32), (49, 32), (49, 42), (14, 42), (14, 32)],
        shell,
    )
    draw.line([(11, 31), (31, 15), (32, 15), (52, 31)], line)
    draw.polygon([(17, 32), (31, 21), (32, 21), (46, 32), (46, 41), (17, 41)], line)
    draw.polygon([(18, 33), (31, 23), (32, 23), (45, 33), (45, 41), (18, 41)], shell)
    for i in range(6):
        y = 18 + round(i * 2.35)
        for x in (31 - i * 3, 32 + i * 3):
            draw.line((x, y, x, y + 1), white if i % 2 == 0 else lamp)

    for x in (16, 20, 24, 39, 43, 47):
        draw.rectangle(
            (x, 29 if 21 < x < 41 else 32, x + 1, 39),
            accent if x < 32 else lamp,
        )

    for y in range(30, 39, 3):
        draw.line((25, y, 38, y), line)

    draw.ellipse((28, 26, 35, 33), lamp)
    draw.ellipse((30, 28, 33, 31), white)
    draw.line((25, 36, 38, 36), accent)
    draw.line([(28, 35), (31, 38), (34, 35)], shell)
    draw.rectangle((26, 38, 37, 41), shell)
    draw.ellipse((31, 35, 32, 36), shell)
    draw.line((31, 36, 31, 38), shell)
    draw.line((26, 39, 37, 39), lamp)
    return np.asarray(image, dtype=np.uint8)


_PYRAMID = _pyramid()
_STAGE = _PYRAMID != 0
_SKYLINE = np.maximum((12 - Y) / 7, (D - 14) / 8).clip(0, 1)[..., None]
_STAGE_SKYLINES = {
    stage: _SKYLINE * ~mask[..., None] for stage, mask in EQUALISER_MASKS.items()
}
_HAZE = sum(
    (np.exp(-((D - x) ** 2 / 14 + (Y - 36) ** 2 / 32)) for x in (8.5, 15.5)),
    start=np.zeros_like(X),
)
_SPOTS = sum(
    (np.exp(-((D - x) ** 2 / 2 + (Y - 36) ** 2 / 8)) for x in (8.5, 15.5)),
    start=np.zeros_like(X),
)


@lru_cache(maxsize=48)
def _flags(step: int, *, night: bool, pyramid: bool) -> NDArray[np.uint8]:
    """Bend the flag tips around their poles in twelve wind poses.

    Args:
        step: Position in the wind cycle.
        night: Keep the night flags below the fireworks.
        pyramid: Include the small flag on the tip of the stage.

    Returns:
        Colour indices for the festival flags and their poles.
    """
    image = Image.new("L", (64, 64))
    draw = ImageDraw.Draw(image)
    phase = step * tau / 12
    for x, y, lean in (
        (3, 19 if night else 10, 5),
        (49, 22 if night else 13, 5),
        (57, 25, 4),
    ):
        tip = x + 1 + round(sin(phase + x))
        width = 9 if x == 49 else 7
        wave = round(1.6 * sin(phase + x + 1))
        draw.line((x + lean, 47, tip, y), 16)
        draw.polygon(
            [
                (tip, y),
                (tip + 3, y + 1),
                (tip + width, y + wave),
                (tip + width - 1, y + 3 + wave),
                (tip + width, y + 5 + wave),
                (tip + 3, y + 6),
                (tip, y + 5),
            ],
            16,
        )
        draw.line(
            (tip + 1, y + 4, tip + width - 2, y + 1 + wave),
            246 if x == 49 else 151,
        )
        draw.point((tip, y - 1), 255)

    if pyramid:
        draw.line((31, 15, 31, 10), 16)
        draw.polygon([(32, 10), (37, 11 + round(sin(phase))), (32, 13)], 151)

    return np.asarray(image, dtype=np.uint8)


_ANGLES = np.arange(16) * tau / 16
_TRAILS = np.array([0.39, 0.54, 0.72, 1.0])[:, None] * (0.96 + 0.16 * np.sin(_ANGLES * 7))
_SPARK_X = _TRAILS * np.cos(_ANGLES)
_SPARK_Y = _TRAILS * np.sin(_ANGLES)
_BURSTS = (
    (10, 10, 8, (255, 68, 148), (255, 232, 160)),
    (51, 14, 7, (49, 228, 251), (210, 255, 255)),
    (41, 5, 3, (255, 131, 80), (255, 214, 166)),
)


def _fireworks(rgb: NDArray[np.float32], age: float, power: float) -> None:
    """Expand staggered bursts with drag, falling trails and a short fade.

    Args:
        rgb: Sky to light.
        age: Seconds since a qualifying kick.
        power: Beat intensity from zero to one.
    """
    for i, (x, y, radius, outer, core) in enumerate(_BURSTS):
        t = age - i * 0.09
        if not 0 <= t < 1:
            continue

        spread = radius * (1 - exp(-6 * t))
        xs = np.rint(x + _SPARK_X * spread).astype(np.intp)
        ys = np.rint(y + _SPARK_Y * spread + 6 * t**2).astype(np.intp)
        fade = min(1, 1.7 * (1 - t)) * power
        sparks = np.array([core, core, outer, outer], dtype=np.float32)
        rgb[ys, xs] += (sparks[:, None, :] - rgb[ys, xs]) * fade


def _searchlights(
    rgb: NDArray[np.float32],
    motion: AudioMotion,
    rig: Lighting,
    power: float,
    *,
    night: bool,
) -> None:
    """Swing mirrored beams from the truss over the field.

    Args:
        rgb: Sky to light.
        motion: Midrange-driven clock and bass movement.
        rig: Selected lighting choreography.
        power: Beat intensity from zero to one.
        night: Use cool beams under the stars.
    """
    phase = motion.flow
    swing = 7 * sin(phase * (0.7 if rig is Lighting.HYPNOTIC else 1.3))
    strength = 0.48 + power * (0.48 * motion.bounce + 0.3 * motion.mids)
    if rig is Lighting.BLACKOUT:
        strength = motion.kick * power
    elif rig is Lighting.INDUSTRIAL:
        swing = 5 * motion.swing * power

    tints = (
        ((36, 138, 213), (231, 28, 160), (23, 179, 180))
        if night
        else ((129, 77, 34), (158, 105, 24), (150, 96, 66))
    )
    for i, colour in enumerate(tints):
        y = 25 - i * 3
        u = (y - Y[:y]) / (y + 6)
        target = 44 - 18 * i + swing * (1 if i != 1 else -1)
        distance = D[:y] - ((8.5 - i * 2.5) * (1 - u) + target * u)
        width = 0.6 + u * (0.55 if rig is Lighting.LASER_TUNNEL else 1.6)
        ray = np.exp(-((distance / width) ** 2)) * (1 - u) ** 1.6
        rgb[:y] += ray[..., None] * (np.array(colour, np.float32) * strength)


def paint_festival(
    rgb: NDArray[np.float32],
    colours: NDArray[np.float32],
    rave: Rave,
    motion: AudioMotion,
    rig: Lighting,
) -> None:
    """Compose the outdoor skyline and the independently selectable Pyramid stage.

    Args:
        rgb: Illuminated room before the audience is composited.
        colours: Active palette lookup.
        rave: Current show and percussion cues.
        motion: Live audio envelopes.
        rig: Effective lighting choreography.
    """
    look = rave.look
    pyramid = look.stage is Stage.PYRAMID
    night = look.palette is Palette.MIDNIGHT
    power = rave.intensity / 100
    if look.festival_sky:
        sky = _sky(night=night)
        if pyramid:
            rgb[:] = sky
        else:
            rgb += (sky - rgb) * _STAGE_SKYLINES.get(look.stage, _SKYLINE)

        _searchlights(rgb, motion, rig, power, night=night)
        if night:
            _fireworks(rgb, motion.elapsed - rave.firework_at, power)

    if pyramid:
        rgb[_STAGE] = colours[_PYRAMID[_STAGE]]
        energy = 0.13 + power * (0.61 * motion.kick + 0.38 * motion.bass)
        tint = (
            colours[246] * np.array([0.24, 0.4, 1], np.float32)
            if night
            else colours[151] * 0.77
        )
        rgb += _HAZE[..., None] * (tint * energy)
        rgb += _SPOTS[..., None] * (180 * energy)
        rgb[_PYRAMID == 255] += 65 + 55 * motion.treble * power

    if look.festival_sky:
        flags = _flags(int(motion.flow * 4) % 12, night=night, pyramid=pyramid)
        mask = flags != 0
        rgb[mask] = colours[flags[mask]]

    np.minimum(rgb, 255, out=rgb)
