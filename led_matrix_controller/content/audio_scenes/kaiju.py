"""A lava-maned ape and a frilled sea dragon face off above the city."""

from __future__ import annotations

from math import sin
from typing import TYPE_CHECKING

from PIL import ImageDraw

from .pixels import sky, stars

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion
    from PIL import Image

_INK = "#100e29"
_COAL = "#432040"
_EMBER = "#ff5732"
_GOLD = "#ffca54"
_FOAM = "#a5fff7"
_REEF = "#087c96"
_DEEP = "#14375f"


def _ape(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Wind up a basalt fist, then extend it across the skyline on odd kicks.

    Args:
        draw: Skyline canvas.
        motion: Shared beat and band envelopes.
    """
    punch = max(0, motion.swing)
    x = 12 + round(5 * motion.swing)
    y = 20 + round(1.3 * sin(motion.flow * 2) - 2 * punch)
    draw.ellipse((-10, y + 4, x + 9, 62), _INK)
    draw.ellipse((x - 9, y + 7, x + 7, 52), "#92394a")
    for row in (34, 39, 44):
        draw.line((x - 6, row, x, row + 3, x + 5, row), _EMBER, 2)

    for i in range(4):
        left = x - 12 + i * 4
        tip = y - 10 - round(3 * motion.mids + sin(7 * motion.flow + i))
        draw.polygon((left, y, left - 1, tip, left + 8, y - 3), _EMBER)
        draw.line((left, tip, left + 3, y - 4), _GOLD)

    draw.ellipse((x - 11, y - 8, x + 8, y + 11), _INK)
    draw.circle((x - 8, y + 1), 3, _COAL, "#be4743")
    draw.rounded_rectangle((x - 5, y - 5, x + 8, y + 5), 4, "#813449")
    draw.line((x - 5, y - 4, x + 3, y - 1, x + 8, y - 4), _INK, 3)
    draw.line((x - 2, y - 1, x + 1, y), _GOLD, 2)
    draw.line((x + 6, y - 1, x + 7, y - 2), _GOLD, 2)

    chin = y + 9 + round(4 * motion.mids)
    draw.rounded_rectangle((x - 2, y + 1, x + 10, chin), 4, "#d2644f", _INK)
    draw.ellipse((x + 2, y + 1, x + 9, y + 4), _INK)
    draw.rounded_rectangle((x, y + 5, x + 9, chin - 1), 2, _INK)
    draw.line((x + 3, chin - 2, x + 7, chin - 2), "#fa4161")
    for tooth in (x + 1, x + 8):
        draw.polygon((tooth - 1, y + 5, tooth + 1, y + 5, tooth, y + 8), "#fff3b2")

    fist = 17 + round(21 * punch)
    knuckles = 36 - round(10 * punch + 2 * motion.mids)
    draw.circle((2, 34), 9, _COAL, _EMBER)
    draw.line((1, 34, 9, 40, fist, knuckles), _INK, 12)
    draw.line((0, 32, 9, 37, fist, knuckles - 2), _COAL, 6)
    draw.line((1, 30, 7, 35, 11, 34, fist, knuckles - 4), _EMBER, 2)
    draw.rounded_rectangle(
        (fist - 6, knuckles - 5, fist + 5, knuckles + 6),
        3,
        _COAL,
        _INK,
    )
    for i in range(3):
        row = knuckles - 5 + i * 3
        draw.rounded_rectangle((fist - 1, row, fist + 5, row + 3), 1, "#aa3f44", _INK)
        draw.line((fist + 2, row + 1, fist + 4, row + 1), _GOLD)
    draw.rounded_rectangle((fist - 5, knuckles - 5, fist, knuckles), 2, "#d05147", _INK)


def _dragon(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Stomp on even kicks and breathe light when bass outlasts the attack.

    Args:
        draw: Skyline canvas.
        motion: Shared beat and band envelopes.
    """
    stomp = max(0, -motion.swing)
    x = 48 + round(7 * motion.swing)
    y = 20 + round(1.5 * sin(2 * motion.flow + 2) + 5 * stomp)
    draw.line((61, 56, 56, 36, x + 4, y), _INK, 23)
    draw.line((61, 56, 56, 36, x + 4, y), _DEEP, 20)
    draw.line((52, 52, 49, 39, x, y + 6), _REEF, 8)
    for row in (35, 39, 43):
        draw.line((47, row, 53, row + 2, 56, row), "#46d7cc", 2)

    for i in range(4):
        tip = x + 7 + 3 * i
        top = y - 14 + i * 5 - round(3 * motion.bass)
        draw.polygon((x - 4, y, tip, top, x + 9, y + 8), "#6056d8")
        draw.line((x, y + 2, tip, top), "#48fff5", 2)

    draw.ellipse((x - 7, y - 7, x + 10, y + 7), _REEF, _INK)
    draw.polygon((x - 6, y - 4, x - 1, y - 12, x, y - 5), _FOAM)
    jaw = y + 7 + round(4 * motion.mids + 3 * motion.bass)
    draw.polygon((x - 12, y + 2, x + 5, y, x + 2, y + 7, x - 10, jaw), _INK)
    draw.line((x - 10, jaw, x + 3, y + 6), "#44d7c3", 3)
    draw.rounded_rectangle((x - 13, y - 2, x + 1, y + 3), 2, "#26b6b0")
    draw.line((x - 11, y - 1, x - 10, y - 1), _INK)
    for tooth in range(x - 11, x, 4):
        draw.polygon((tooth, y + 3, tooth + 2, y + 3, tooth, y + 6), _FOAM)

    draw.line((x - 4, y, x + 4, y - 4), _DEEP, 4)
    draw.line((x - 3, y, x + 1, y - 2), "#faff73", 2)
    draw.line((x - 4, y - 2, x + 4, y - 6), _FOAM)
    wrist = 38 + round(10 * stomp)
    draw.line((59, 33, 53, wrist - 2, 41, wrist), _DEEP, 8)
    draw.line((58, 31, 53, wrist - 5, 40, wrist - 2), _REEF, 4)
    for claw in (38, 42, 46):
        draw.polygon((claw, wrist - 2, claw + 3, wrist - 2, claw - 1, wrist + 3), _FOAM)

    charge = min(1.0, max(0.0, 1.7 * motion.bass - motion.bounce - motion.kick - 0.08))
    reach = round(27 * charge)
    if reach:
        source = (x - 9, (jaw + y + 3) // 2)
        target = (source[0] - reach, source[1] + round(6 * charge))
        draw.line((source, target), "#3469fe", 1 + round(7 * charge))
        draw.line((source, target), "#23efff", 1 + round(4 * charge))
        draw.line((source, target), "white", 1 + round(charge))
        draw.circle(target, round(3 * charge), _FOAM)


def kaiju_clash(motion: AudioMotion) -> Image.Image:
    """Stage a duel against a sunset with high-frequency sparks and window flashes.

    Args:
        motion: Shared beat and band envelopes.

    Returns:
        One native-resolution city scene.
    """
    image = sky("#1d1147", "#ff7972").copy()
    draw = ImageDraw.Draw(image)
    stars(draw, motion, 16)
    draw.circle((31, 15), 12, "#fa6766")
    draw.circle((31, 15), 10, "#ffb769")
    draw.circle((31, 15), 8, "#ffe6a0")
    for i in range(6):
        x = (i * 15 + int(motion.elapsed * 2)) % 80 - 16
        draw.line((x, 4 + 3 * i, x + 14, 4 + 3 * i), "#e46b91", 2)

    for x in range(0, 64, 4):
        roof = 44 - x * 7 % 12
        draw.rectangle((x, roof, x + 3, 63), "#612760")
        draw.line((x + 1, roof, x + 1, roof - 3), "#612760")
        draw.point((x + 1, roof - 3), "#ff9095")

    _dragon(draw, motion)
    _ape(draw, motion)
    impact = max(0, 2 * motion.bounce - 1)
    cx, cy = (42, 26) if motion.beat % 2 else (41, 51)
    if length := round(9 * impact):
        for side in (-1, 1):
            draw.line((cx, cy, cx + side * length, cy - length), _GOLD, 2)

        draw.line((cx, cy - length, cx, cy + length), "white")
        draw.circle((cx, cy), round(3 * impact), "#fff5b3")

    for i in range(10):
        x = 7 * i - 2
        roof = 55 - (11 * i % 10) + round(2 * motion.kick)
        draw.rectangle((x, roof, x + 6, 63), _INK)
        draw.line((x, roof, x + 5, roof), "#754368")
        for row in range(roof + 2, 63, 3):
            for col in (x + 1, x + 4):
                glow = (col * 3 + row * 7) % 11
                colour = _GOLD if glow < 1 + motion.treble * 30 else "#574779"
                draw.line((col, row, col + 1, row), colour)

    for i in range(min(28, round(75 * motion.treble))):
        phase = (motion.elapsed * 2 + i * 0.37) % 1
        x = round(32 + (i * 19 % 61 - 30) * phase)
        row = round(52 - (i % 13 + 12) * 4 * phase * (1 - phase))
        draw.line((x, row, x + i % 3 - 1, row + 1), _GOLD if i % 3 else _INK)

    return image
