"""Surreal and abstract scenes driven by the same live spectrum as the dancers."""

from __future__ import annotations

from math import cos, pi, sin, tau
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw

from .pixels import sky, stars

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion

_NIGHT = "#0b0925"


def _eye(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Open a floating eye and rotate its halo of golden sigils.

    Args:
        draw: Shrine canvas.
        motion: Current sound and timing cues.
    """
    y = 25 + round(1.5 * sin(motion.elapsed * 1.6) - 2 * motion.bounce)
    radius = 16 + round(2 * motion.bass)
    draw.circle((32, y), radius, "#181243", "#ab6998")
    draw.circle((32, y), radius - 3, "#371657", "#704083")
    for n in range(12):
        angle = tau * n / 12 + motion.flow * 0.27
        x = 32 + round(radius * cos(angle))
        row = y + round(radius * sin(angle))
        draw.polygon((x, row - 2, x + 1, row, x, row + 2, x - 1, row), "#ffc880")
        draw.point((x, row), "#ffffd5" if n % 4 == motion.beat % 4 else "#602559")

    height = 4 + round(4 * motion.bass + 3 * motion.kick)
    arc = [round(height * (1 - (x / 14) ** 2)) for x in range(-14, 15)]
    for x, half in enumerate(arc, 18):
        draw.line((x, y - half, x, y + half), "#f7be83")
        draw.point((x, y - half), "#fffddf")
        draw.point((x, y + half), "#c7507d")

    iris = 32 + round(2 * sin(motion.flow * 1.3) + 2 * motion.swing)
    draw.circle((iris, y), height - 1, "#14d9ba", "#113456")
    draw.circle((iris, y), height - 2, "#228695", "#5ffff1")
    draw.ellipse((iris - 1, y - height + 1, iris + 1, y + height - 1), _NIGHT)
    draw.point((iris - 2, y - 1), "white")


def the_watcher(motion: AudioMotion) -> Image.Image:
    """Wake the eye above a candlelit stairway.

    Args:
        motion: Current sound and timing cues.

    Returns:
        A mysterious shrine with a hovering, opening eye.
    """
    image = sky("#080826", "#b02f87").copy()
    draw = ImageDraw.Draw(image)
    stars(draw, motion, 40)
    draw.arc((10, 3, 54, 49), 180, 360, "#643886", 3)
    draw.arc((12, 5, 52, 47), 180, 360, "#e6a55a")
    for side in (-1, 1):
        x = 32 + 23 * side
        draw.rectangle((x - 3, 21, x + 3, 50), "#1a1033")
        draw.rectangle((x - 5, 20, x + 5, 23), "#422060", _NIGHT)
        draw.line((x - side * 2, 24, x - side * 2, 47), "#a24e87")
        draw.line((x, 27, x, 43), "#563170")
        for height in range(28, 44, 5):
            draw.point((x, height), "#f99851")

    _eye(draw, motion)
    draw.rectangle((0, 46, 63, 63), _NIGHT)
    for row in range(6):
        spread = 9 + row * 3
        y = 46 + row * 3
        draw.rectangle((32 - spread, y, 32 + spread, y + 2), "#391e58")
        draw.line((32 - spread, y, 32 + spread, y), "#be568c")
        draw.line((29 - row, y, 35 + row, y), "#f89c83")

    for i, x in enumerate((3, 9, 16, 48, 55, 61)):
        y = 55 - i % 3 * 3
        height = 4 + round(2 * motion.kick + sin(i + 6 * motion.flow))
        draw.rectangle((x - 1, y, x + 1, y + 5), "#b25b65")
        draw.polygon((x - 2, y, x, y - height, x + 2, y), "#ff7738")
        draw.line((x, y, x, y - 2), "#fff89b")

    return image


def _car(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Steer a wedge-shaped sports car and flare the twin exhausts.

    Args:
        draw: Road canvas.
        motion: Current sound and timing cues.
    """
    x = 32 + round(4 * sin(motion.flow * 1.6) + 2 * motion.swing)
    y = 50 - round(2 * motion.bounce)
    draw.ellipse((x - 15, y + 3, x + 15, y + 8), "#511184")
    draw.polygon((x - 14, y, x - 8, y - 7, x + 8, y - 7, x + 14, y), "#dc247e", "#ff8e92")
    draw.polygon((x - 10, y - 1, x - 7, y - 6, x + 7, y - 6, x + 10, y - 1), "#231343")
    draw.line((x - 6, y - 5, x + 6, y - 5), "#8541bb")
    draw.rounded_rectangle((x - 14, y, x + 14, y + 6), 2, "#a31667", _NIGHT)
    draw.line((x - 13, y, x + 13, y), "#ff6096")
    for side in (-1, 1):
        wheel = x + side * 10
        draw.rectangle((wheel - 2, y + 5, wheel + 2, y + 7), _NIGHT)
        draw.rectangle((wheel - 2, y + 2, wheel + 2, y + 3), "#ff5338")
        draw.line((wheel - 1, y + 2, wheel + 1, y + 2), "#fffbc3")
        exhaust = x + side * 6
        length = round(2 * motion.mids + 6 * motion.kick)
        draw.polygon(
            (exhaust - 1, y + 6, exhaust, y + 6 + length, exhaust + 1, y + 6),
            "#3bd9ff",
        )

    draw.rectangle((x - 2, y + 3, x + 2, y + 4), "#ffc6c8")


def neon_drive(motion: AudioMotion) -> Image.Image:
    """Race into a striped sunset past a skyline and a moving neon grid.

    Args:
        motion: Current sound and timing cues.

    Returns:
        A synthwave drive with beat-driven suspension and exhaust.
    """
    image = sky("#150a4a", "#fa3c96").copy()
    draw = ImageDraw.Draw(image)
    stars(draw, motion, 24)
    radius = 13 + round(2 * motion.bass)
    for dy in range(-radius, radius + 1):
        if dy > 0 and dy % 3 == 0:
            continue

        half = round((radius**2 - dy**2) ** 0.5)
        draw.line(
            (32 - half, 20 + dy, 32 + half, 20 + dy),
            (255, 137 - 6 * dy, 85 + 3 * dy),
        )

    for x in range(0, 64, 3):
        roof = 33 - (x * 7 % 8)
        draw.rectangle((x, roof, x + 2, 35), "#4c207e")
        draw.point((x + 1, roof + 1), "#ff8972")

    draw.polygon(
        (0, 20, 7, 27, 12, 25, 27, 35, 49, 29, 56, 22, 64, 27, 64, 39, 0, 39),
        _NIGHT,
    )
    for x, y, lean in ((7, 13, -4), (54, 16, 5)):
        draw.line((x, y, x + lean, 33), _NIGHT, 2)
        for side in (-1, 1):
            draw.polygon(
                (x, y, x + 6 * side, y - 5, x + 9 * side, y - 4, x + 5 * side, y - 3),
                _NIGHT,
            )
            draw.polygon(
                (x, y, x + 6 * side, y - 1, x + 10 * side, y + 3, x + 4 * side, y + 1),
                _NIGHT,
            )
            draw.line((x, y, x + side * 4, y + 6), _NIGHT, 2)

    draw.rectangle((0, 35, 63, 63), "#28105a")
    for x in range(-120, 190, 15):
        draw.line((32, 34, x, 63), "#68279a")

    for i in range(7):
        depth = ((i + motion.flow * 3) % 7 / 7) ** 2
        y = 35 + round(28 * depth)
        draw.line((0, y, 63, y), "#c738bd")

    draw.polygon((26, 35, 38, 35, 63, 63, 0, 63), "#130e32")
    for side in (-1, 1):
        draw.line((32 + side * 6, 35, 32 + side * 31, 63), "#ff478e", 2)
        for i in range(4):
            depth = ((i + motion.flow * 3) % 4 / 4) ** 2
            x = 32 + side * round(3 + 16 * depth)
            y = 35 + round(28 * depth)
            draw.line(
                (x, y, x + side * round(4 * depth), y + round(7 * depth)),
                "#65ecff",
            )

    _car(draw, motion)
    return image


_Y, _X = np.mgrid[-31.5:32.5, -31.5:32.5]
_RADIUS = np.hypot(_X, _Y)
_THETA = np.arctan2(_Y, _X)


def prism_bloom(motion: AudioMotion) -> Image.Image:
    """Rotate nested petals, pushing the luminous contours out on each kick.

    Args:
        motion: Current sound and timing cues.

    Returns:
        An eightfold flower of cyan, violet and amber light.
    """
    angle = _THETA + 0.24 * motion.flow
    phase = 2 * motion.elapsed + 0.16 * _RADIUS
    lobes = np.cos(8 * angle + np.sin(phase))
    folds = np.cos(8 * angle - 0.21 * _RADIUS - 1.7 * motion.flow)
    distance = _RADIUS / (1 + 0.23 * motion.bounce)
    outer = distance - 22 - 6 * lobes - 3 * motion.bass
    inner = distance - 12 - 5 * folds - 2 * motion.kick
    core = distance - 5 - 2 * lobes
    ice = 1 / (1 + outer**2 * 0.75)
    rose = 1 / (1 + inner**2 * 0.46)
    fire = 1 / (1 + core**2)
    rays = (0.2 + motion.mids * 0.4) * np.maximum(0, folds) ** 3
    sparkle = motion.treble * np.maximum(0, np.cos(pi * distance / 4 + phase)) ** 12
    rgb = np.stack(
        (
            9 + 55 * ice + 240 * rose + 255 * fire + 120 * rays,
            4 + 228 * ice + 24 * rose + 164 * fire + 100 * sparkle,
            30 + 225 * ice + 151 * rose + 95 * fire + 160 * rays,
        ),
        axis=2,
    )
    return Image.fromarray(rgb.clip(max=255).astype(np.uint8))
