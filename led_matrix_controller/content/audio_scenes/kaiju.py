"""A lava-maned ape and a blue-spined sea dragon face off above the city."""

from __future__ import annotations

from math import sin
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

from .pixels import sky, stars

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion

_INK = "#100e29"
_COAL = "#432040"
_EMBER = "#ff5732"
_GOLD = "#ffca54"
_BONE = "#fff1ba"
_FOAM = "#a5fff7"
_REEF = "#087c96"
_DEEP = "#0d2d50"


def _sprite(rows: tuple[str, ...], palette: dict[str, str]) -> Image.Image:
    """Prepare a transparent pixel mask once so moving features stay crisp.

    Args:
        rows: Pixel rows with dots for transparent space.
        palette: Colour for each opaque pixel symbol.

    Returns:
        A sprite for compositing over the animated body.
    """
    sprite = Image.new("RGBA", (max(map(len, rows)), len(rows)))
    pixels = ImageDraw.Draw(sprite)

    for y, row in enumerate(rows):
        for x, symbol in enumerate(row):
            if symbol != ".":
                pixels.point((x, y), palette[symbol])

    return sprite


_APE = _sprite(
    (
        "......++++++",
        "....++######++",
        "...+##########++",
        "..+####11##2222222##",
        ".+##222111###1112222#",
        ".##221111122#########",
        "###21####1122##+++##",
        "###1#3333#1122######",
        "##1#33##33#111###333333#",
        "##1#33#133#11##333##3#33#",
        "##1#233#33#11#33333#3333#",
        "###1#2333#11#22333333333#",
        ".##11####11##22##*******#",
        "..##111111##222##**####*#",
        "...##1111##222###**####*",
        "...###11##2222###*#####*",
        "....#####2222####*",
        "......###.#22##",
        ".......#...#2##",
        "............###",
    ),
    {"#": _INK, "1": _COAL, "2": "#80364a", "3": "#d37150", "+": _GOLD, "*": _BONE},
)

_DRAGON = _sprite(
    (
        "..........22222",
        ".........22222222",
        ".......22########2",
        "......221#++##11122",
        "....222##++#12222122",
        "..2222211122222222122",
        ".2##222222211111122122",
        "222222221111111112222122",
        ".1**1**1*#####12222211122",
        "..**#**#*###12222211111122",
        "...*..*...#122222111111222",
        ".........#1222211111112222",
    ),
    {"#": _INK, "1": _DEEP, "2": "#20577a", "+": _GOLD, "*": _FOAM},
)


def _ape(image: Image.Image, draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Open the ape's profile in a roar and extend the fist on odd kicks.

    Args:
        image: City scene receiving the face.
        draw: Drawing context for the body and jaw.
        motion: Shared beat and band envelopes.
    """
    punch = max(0, motion.swing)
    x = round(4 * motion.swing)
    y = 16 + round(sin(motion.flow * 2) - 2 * punch)
    draw.ellipse((-10, y + 6, x + 18, 62), _INK)
    draw.polygon((0, 38, 16, 43, 20, 52, 8, 53), "#8e3747")
    draw.line((0, 44, 8, 46, 14, 51), _EMBER, 2)
    for i in range(3):
        left = x + 4 * i
        tip = y - 2 - round(2 * motion.mids + sin(7 * motion.flow + i))
        draw.polygon((left - 3, y + 10, left, tip, left + 5, y + 4), _EMBER)
        draw.line((left, tip, left + 2, y + 2), _GOLD, 2)

    chin = y + 20 + round(4 * motion.mids)
    draw.polygon((x + 11, y + 9, x + 22, y + 11, x + 21, chin, x + 14, chin), _INK)
    draw.line((x + 13, y + 16, x + 15, chin, x + 20, chin), "#80364a", 2)
    draw.polygon(
        (x + 16, chin - 4, x + 17, chin - 4, x + 20, chin - 1, x + 16, chin - 1),
        "#fe4053",
    )
    draw.line((x + 17, chin - 1, x + 20, chin - 1), _BONE)
    draw.point(((x + 17, chin - 2), (x + 20, chin - 2)), _BONE)
    image.paste(_APE, (x, y), _APE)

    fist = 18 + round(21 * punch)
    knuckles = 42 - round(14 * punch + 2 * motion.mids)
    draw.circle((3, 36), 8, _COAL, _EMBER)
    draw.line((1, 35, 9, 41, fist, knuckles), _INK, 11, joint="curve")
    draw.line((0, 33, 9, 38, fist, knuckles - 2), _COAL, 6)
    draw.line((1, 31, 7, 36, 11, 35, fist, knuckles - 4), _EMBER, 2)
    draw.rounded_rectangle(
        (fist - 5, knuckles - 5, fist + 5, knuckles + 5),
        3,
        _COAL,
        _INK,
    )
    for i in range(3):
        row = knuckles - 5 + i * 3
        draw.rounded_rectangle((fist - 1, row, fist + 5, row + 3), 1, "#aa3f44", _INK)
        draw.line((fist + 2, row + 1, fist + 4, row + 1), _GOLD)

    draw.rounded_rectangle((fist - 4, knuckles - 5, fist, knuckles), 2, "#aa3f44", _INK)


def _dragon(image: Image.Image, draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Light branching back plates and open the lower jaw around the beam.

    Args:
        image: City scene receiving the head.
        draw: Drawing context for the neck, plates, lower jaw and claws.
        motion: Shared beat and band envelopes.
    """
    stomp = max(0, -motion.swing)
    x = 34 + round(5 * motion.swing)
    y = 19 + round(sin(2 * motion.flow + 2) + 4 * stomp)
    glow = (36 + round(90 * motion.bass), 197 + round(58 * motion.bass), 255)
    for i in range(3):
        root = x + 16 + i * 5
        edge = y + i * 7 - 2
        draw.polygon(
            (
                (root, edge + 6),
                (root - 2, edge - 2),
                (root + 2, edge + 1),
                (root + 3, edge - 5),
                (root + 5, edge - 2),
                (root + 5, edge),
                (root + 9, edge - 4),
                (root + 9, edge - 3),
                (root + 6, edge + 2),
                (root + 7, edge + 2),
                (root + 4, edge + 7),
            ),
            glow,
        )
        draw.line((root + 2, edge + 5, root + 4, edge + 2, root + 6, edge + 2), _REEF, 2)
        draw.line((root + 2, edge + 1, root + 3, edge - 3), "#4aeefa", 2)

    draw.polygon((x + 7, y + 5, x + 15, y, 65, 35, 66, 58, 46, 53, x + 9, y + 14), _DEEP)
    draw.line((x + 14, y + 1, x + 18, y + 5, 64, 35), "#15527a", 2)
    draw.line((x + 16, y + 10, 44, 37, 44, 44), _REEF, 2)
    draw.line((63, 35, 57, 35, 51, 39), _REEF, 2)

    jaw = y + 16 + round(2 * motion.mids + 2 * motion.bass)
    draw.polygon(
        (x + 3, y + 7, x + 14, y + 6, x + 13, y + 12, x + 5, jaw, x + 4, jaw - 3),
        _INK,
    )
    draw.line((x + 4, jaw, x + 7, jaw - 1, x + 16, y + 8), "#20577a", 4)
    draw.line((x + 6, jaw - 2, x + 7, jaw - 3, x + 9, jaw - 4), glow, 3)
    for tooth in (4, 6):
        row = jaw - tooth // 3
        draw.line((x + tooth, row, x + tooth, row - 1), _FOAM)

    image.paste(_DRAGON, (x, y), _DRAGON)

    wrist = 40 + round(8 * stomp)
    draw.line((60, 38, 54, wrist + 3, 41, wrist), _DEEP, 8)
    draw.line((55, wrist + 1, 51, wrist + 1, 47, wrist - 1, 40, wrist - 1), _REEF, 3)
    draw.line((45, wrist + 1, 49, wrist + 4, 54, wrist + 5), _REEF, 2)
    for claw in (38, 41, 44):
        draw.polygon(
            (
                (claw + 2, wrist - 2),
                (claw + 4, wrist - 2),
                (claw + 1, wrist + 1),
                (claw, wrist + 4),
                (claw, wrist),
            ),
            _FOAM,
        )

    charge = min(1.0, max(0.0, 1.7 * motion.bass - motion.bounce - motion.kick - 0.08))
    reach = round(27 * charge)
    if reach:
        source = (x + 6, (jaw + y + 8) // 2)
        target = (source[0] - reach, source[1] + round(6 * charge))
        draw.line((source, target), "#3469fe", 1 + round(7 * charge))
        draw.line((source, target), "#23efff", 1 + round(4 * charge))
        draw.line((source, target), "white", 1 + round(charge))
        draw.circle(target, round(3 * charge), _FOAM)


def _skyline(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Light each tower from street level and hold one window at the recent peak.

    Args:
        draw: City canvas below the monsters.
        motion: Bass-to-treble meters and the impact of the current kick.
    """
    heights = (5, 4, 6, 5, 4, 5, 3, 5, 4, 6)
    lights = ("#e5ac46", "#e98e36", "#f5682d", "#ff4235")
    for i, (floors, band) in enumerate(zip(heights, motion.bands, strict=True)):
        left = i * 64 // len(heights)
        right = (i + 1) * 64 // len(heights) - 1
        roof = 63 - floors * 3 + round(motion.kick)
        draw.rectangle((left, roof, right, 63), _INK)
        draw.line((left, roof, right - 1, roof), "#754368")

        level = round(floors * band.level)
        peak = round(floors * band.peak)
        for floor in range(1, floors + 1):
            row = 65 - floor * 3
            tint = round((floor - 1) * (len(lights) - 1) / (floors - 1))
            for side, col in enumerate((left + 1, left + 4)):
                if floor <= level:
                    colour = lights[tint]
                elif floor == peak and side == i % 2:
                    colour = "#ffd979"
                else:
                    occupied = (i * 7 + floor * 3 + side) % 9 == 0
                    colour = "#80563c" if occupied else "#302843"

                draw.line((col, row, col + 1, row), colour)


def kaiju_clash(motion: AudioMotion) -> Image.Image:
    """Stage a duel over an equaliser skyline with high-frequency sparks.

    Args:
        motion: Shared beat and band envelopes.

    Returns:
        One native-resolution city scene.
    """
    image = sky("#170e3b", "#ce5c68").copy()
    draw = ImageDraw.Draw(image)
    stars(draw, motion, 16)
    draw.circle((31, 15), 12, "#bd495b")
    draw.circle((31, 15), 10, "#cb804f")
    draw.circle((31, 15), 8, "#d2a66f")
    for i in range(6):
        x = (i * 15 + int(motion.elapsed * 2)) % 80 - 16
        draw.line((x, 4 + 3 * i, x + 14, 4 + 3 * i), "#b65078", 2)

    for x in range(0, 64, 4):
        roof = 44 - x * 7 % 12
        draw.rectangle((x, roof, x + 3, 63), "#4e2052")
        draw.line((x + 1, roof, x + 1, roof - 3), "#4e2052")
        draw.point((x + 1, roof - 3), "#ca6a7b")

    _dragon(image, draw, motion)
    _ape(image, draw, motion)
    impact = max(0, 2 * motion.bounce - 1)
    cx, cy = (42, 28) if motion.beat % 2 else (41, 50)
    if length := round(9 * impact):
        for side in (-1, 1):
            draw.line((cx, cy, cx + side * length, cy - length), _GOLD, 2)

        draw.line((cx, cy - length, cx, cy + length), "white")
        draw.circle((cx, cy), round(3 * impact), "#fff5b3")

    _skyline(draw, motion)

    for i in range(min(28, round(75 * motion.treble))):
        phase = (motion.elapsed * 2 + i * 0.37) % 1
        x = round(32 + (i * 19 % 61 - 30) * phase)
        row = round(52 - (i % 13 + 12) * 4 * phase * (1 - phase))
        draw.line((x, row, x + i % 3 - 1, row + 1), _GOLD if i % 3 else _INK)

    return image
