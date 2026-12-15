"""Layered 64-pixel crowd silhouettes and reflected stage light."""

from __future__ import annotations

from functools import lru_cache
from math import sin, tau
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw

from .looks import Crowd

if TYPE_CHECKING:
    from numpy.typing import NDArray


def _head(draw: ImageDraw.ImageDraw, x: int, y: int, r: int, shade: int) -> None:
    """Draw a crown, neck and sloping shoulders.

    Args:
        draw: Silhouette canvas.
        x: Centre column.
        y: Crown row.
        r: Head radius in pixels.
        shade: Reflected light at this distance.
    """
    draw.ellipse((x - r, y, x + r - 1, y + 2 * r), shade)
    draw.rectangle((x - r + 1, y + r, x + r - 2, y + 2 * r + 1), shade)
    draw.ellipse((x - 2 * r - 1, y + 2 * r + 1, x + 2 * r, y + 5 * r + 2), shade)
    draw.rectangle((x - 2 * r, y + 3 * r + 1, x + 2 * r, y + 6 * r), shade)


def _arm(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    reach: int,
    rise: int,
    *,
    point: bool,
) -> None:
    """Bend a raised arm and silhouette its fingers.

    Args:
        draw: Crowd canvas.
        x: Shoulder column.
        y: Shoulder row.
        reach: Hand offset to the left or right.
        rise: Hand height above the shoulder.
        point: Raise a single finger or open the hand.
    """
    elbow = (x + round(reach * 0.76), y - rise // 2)
    wrist = x + reach
    top = y - rise
    draw.line(((x, y), elbow), 9, 3)
    draw.line((elbow, (wrist, top)), 9, 2)
    draw.line((wrist, top, wrist, top - 2), 9, 2)
    if point:
        draw.line((wrist, top - 2, wrist + 1, top - 5), 9)
        draw.point((wrist - 1, top - 1), 9)
    else:
        draw.line((wrist - 1, top - 1, wrist - 2, top - 2), 9)
        draw.line((wrist, top - 2, wrist, top - 4), 9)
        draw.line((wrist + 1, top - 1, wrist + 2, top - 3), 9)


def _heart_hands(draw: ImageDraw.ImageDraw, phase: float, lift: int) -> None:
    """Frame a heart-shaped gap between a fan's fingers and thumbs.

    Args:
        draw: Silhouette canvas.
        phase: Sway angle in radians.
        lift: Upward displacement on a kick.
    """
    x = 32 + round(2 * sin(phase))
    y = 35 - lift
    _head(draw, x, 44 - lift, 4, 7)

    for side in (-1, 1):
        elbow = (x + side * 15, 46 - lift)
        wrist = (x + side * 8, y)
        draw.line(((x + side * 6, 55), elbow), 7, 4)
        draw.line((elbow, wrist), 7, 3)
        draw.line(
            (wrist, (x + side * 7, y - 5), (x + side * 4, y - 6), (x, y - 2)),
            7,
            2,
            joint="curve",
        )
        draw.line((wrist, (x, y + 6)), 7, 2)


def _flags(draw: ImageDraw.ImageDraw, phase: float, lift: int) -> None:
    """Wave two flags with a ripple travelling from each pole to its free edge.

    Args:
        draw: Silhouette canvas.
        phase: Sway angle in radians.
        lift: Upward displacement on a kick.
    """
    for base, height, width, direction in ((9, 19, 14, 1), (52, 23, 13, -1)):
        pole = base + round(3 * sin(phase + direction))
        top = height - lift
        draw.line((base, 51, pole, top - 1), 8, 2)
        draw.line((base, 51, pole, top - 1), 64)

        for i in range(width):
            x = pole + i * direction
            y = top + round((1 + i / width) * sin(phase * 3 - i * 0.55))
            draw.line((x, y, x, y + 8), 5)
            band = y + 3
            draw.line((x, band, x, band + 1), 245)
            draw.point((x, y), 41)

    _arm(draw, 26, 54, -2, 12 + lift, point=True)
    _arm(draw, 42, 52, -5, 11 + lift, point=False)


def _surfer(draw: ImageDraw.ImageDraw, phase: float, lift: int) -> None:
    """Carry one dancer across a row of outstretched hands.

    Args:
        draw: Silhouette canvas.
        phase: Sway angle in radians.
        lift: Upward displacement on a kick.
    """
    x = 32 + round(5 * sin(phase))
    y = 36 - 2 * lift + round(sin(2 * phase))

    for shoulder, offset in ((16, -10), (27, -6), (33, 2), (47, 9)):
        hand = x + offset
        draw.line(((shoulder, 50), (hand, y + 1)), 12, 2)
        draw.line((hand - 2, y + 1, hand + 2, y + 1), 12, 2)

    draw.line(((x - 13, y - 4), (x - 9, y - 2), (x + 2, y + 1)), 7, 5)
    draw.ellipse((x - 19, y - 9, x - 12, y - 2), 7)
    draw.line((x - 17, y - 9, x - 14, y - 9), 79)
    _arm(draw, x - 9, y - 2, 5, 8 + lift, point=False)

    for knee, boot in ((-7, -4), (1, 3)):
        foot = y + boot + round(2 * sin(phase * 2))
        draw.line(((x, y + 1), (x + 9, y + knee), (x + 17, foot)), 7, 3)
        draw.line((x + 17, foot, x + 18, foot - 4), 7, 2)


def _glow_sticks(draw: ImageDraw.ImageDraw, phase: float, lift: int) -> None:
    """Sweep glowing batons in staggered arcs across the crowd.

    Args:
        draw: Silhouette canvas.
        phase: Sway angle in radians.
        lift: Upward displacement on a kick.
    """
    for i, x in enumerate(range(6, 64, 10)):
        wave = sin(2 * phase + i * 1.4)
        hand = x + round(2 * wave)
        top = 44 - (i * 4) % 7 - 2 * lift
        draw.line((x, 53, hand, top), 8, 2)

        tip = (hand + round(4 * wave), top - 9 + round(2 * abs(wave)))
        draw.line(((hand, top), tip), 6, 5)
        draw.line(((hand, top), tip), 113, 3)
        draw.line(((hand, top), tip), 255)
        draw.circle((hand, top + 1), 1, 8)


def _gestures(draw: ImageDraw.ImageDraw, crowd: Crowd, phase: float, lift: int) -> None:
    """Pose the dancers above the surrounding heads.

    Args:
        draw: Silhouette canvas.
        crowd: Selected audience arrangement.
        phase: Sway angle in radians.
        lift: Upward displacement on a kick.
    """
    if crowd is Crowd.FESTIVAL_FLAGS:
        _flags(draw, phase, lift)
        return

    if crowd is Crowd.GLOW_STICKS:
        _glow_sticks(draw, phase, lift)
        return

    sway = round(sin(phase))
    if crowd is Crowd.HEART_HANDS:
        _heart_hands(draw, phase, lift)
    elif crowd is Crowd.CROWD_SURFER:
        _surfer(draw, phase, lift)
    elif crowd is Crowd.ON_SHOULDERS:
        y = 34 - lift
        _head(draw, 32 + sway, y, 3, 8)
        draw.rectangle((28, y + 9, 36, 55), 8)
        _arm(draw, 28, y + 9, -11 + sway, 13 + lift, point=False)
        _arm(draw, 36, y + 9, 10 + sway, 14 + lift, point=True)
    elif crowd is Crowd.PACKED:
        _arm(draw, 23, 53, sway - 1, 12 + lift, point=True)
        _arm(draw, 38, 54, 5 - sway, 16 + lift, point=False)
    elif crowd is Crowd.HANDS_UP:
        _arm(draw, 13, 53, sway + 5, 16 + lift, point=True)
        _arm(draw, 47, 53, -3 - sway, 18 + lift, point=False)
        _arm(draw, 26, 55, -4 - sway, 11, point=False)

    if crowd is not Crowd.SPARSE:
        _arm(draw, 6, 57, 4 - sway, 13 + lift, point=False)
        _arm(draw, 60, 56, -5 + sway, 12 + lift, point=True)


@lru_cache(maxsize=96)
def audience(crowd: Crowd, step: int, lift: int) -> NDArray[np.float32]:
    """Pose the audience on a slow sway cycle with a separate bass bounce.

    Args:
        crowd: Arrangement of people in front of the booth.
        step: Sway position in a 24-step loop.
        lift: Upward displacement from the delayed kick.

    Returns:
        A map of reflected light, with zero for uncovered background.
    """
    image = Image.new("L", (64, 64))
    draw = ImageDraw.Draw(image)
    phase = step * tau / 24
    sway = round(sin(phase))
    if crowd is not Crowd.SPARSE:
        for x in range(0, 64, 2):
            top = 43 + (x * 5 // 3) % 4
            draw.rectangle((x, top, x + 1, 63), 84)
            if x % 8 == 0:
                draw.line((x, top, x + sway + 1, top - 3), 55)

        for x in range(-1, 66, 4):
            top = 45 + (x * 3 // 5) % 3 - round(lift * (0.5 + 0.5 * sin(x)))
            _head(draw, x, top, 2, 48)

    for x in range(0, 68, 14 if crowd is Crowd.SPARSE else 7):
        top = 48 + (x * 7 // 3) % 4 - round(lift * (0.5 + 0.5 * sin(x + 1.2)))
        _head(draw, x + round(sin(phase + x)), top, 3, 13)

    _gestures(draw, crowd, phase, lift)

    for x, y, r in (
        (0, 53, 5),
        (12, 56, 5),
        (22, 53, 4),
        (33, 56, 4),
        (44, 54, 5),
        (57, 56, 5),
        (65, 52, 5),
    ):
        _head(draw, x + round(sin(phase + x)), y - lift * (x % 2), r, 2)

    depth = np.asarray(image, dtype=np.float32)
    above = np.roll(depth, 1, axis=0)
    above[0] = 0
    rim = np.minimum(np.maximum(above - depth, 0) * 2.5, 88)
    edge = np.minimum(
        34,
        np.maximum(0, np.arange(64, dtype=np.float32)[:, None] - 37) * 3,
    )
    result: NDArray[np.float32] = np.where(
        depth > 0,
        depth + rim + (above == 0) * edge,
        0,
    )
    return result
