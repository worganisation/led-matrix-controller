"""Shared pixel-art backgrounds and highlights."""

from __future__ import annotations

from functools import cache
from math import sin, sqrt
from typing import TYPE_CHECKING

from PIL import Image, ImageOps
from utils import const

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion
    from PIL.ImageDraw import ImageDraw


@cache
def sky(top: str, bottom: str) -> Image.Image:
    """Prepare a vertical gradient for a scene's fixed palette.

    Args:
        top: Colour at the top of the panel.
        bottom: Colour at the lower edge.

    Returns:
        A shared background to copy before drawing.
    """
    ramp = Image.linear_gradient("L").resize(const.MATRIX_SHAPE)
    return ImageOps.colorize(ramp, top, bottom)


def stars(draw: ImageDraw, motion: AudioMotion, horizon: int) -> None:
    """Twinkle a fixed constellation, catching high notes on the brighter stars.

    Args:
        draw: Scene canvas.
        motion: Treble energy and elapsed time.
        horizon: First row below the stars.
    """
    for i in range(32):
        x, y = (i * 37 + 5) % 64, (i * 31 + i * i // 3 + 3) % horizon
        light = (1 + sin(motion.elapsed * 2 + i * 2.7)) / 2
        value = round(65 + light * (68 + 122 * sqrt(motion.treble)))
        if i % 7 == 0:
            draw.line((x - 1, y, x + 1, y), (value // 2, value // 2, value))
            draw.line((x, y - 1, x, y + 1), (value // 2, value // 2, value))

        draw.point((x, y), (value, value, min(255, value + 66)))
