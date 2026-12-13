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
        ".......++++++",
        ".....++######+++",
        "....+###########++",
        "...+########22222#++",
        "..+#####11##22222222##",
        ".+###222111###11112222#",
        ".###221111122##########",
        "###221####11222##+++##",
        "###11#3333#11222######",
        "##11#33##33#1111###333333#",
        "##11#33#133#111##333##3#33#",
        "##11#233#33#11##33333#3333#",
        "###11#2333#11##22333333333#",
        ".###11####11##222##*******#",
        "..###111111##2222##**####*#",
        "...###1111##2222###**####*",
        "....###11##22222###*#####*",
        ".....#####22222####*",
        "......###22#222###",
        ".......###.#222##",
        "........#...#22##",
        ".............#2##",
    ),
    {"#": _INK, "1": _COAL, "2": "#80364a", "3": "#d37150", "+": _GOLD, "*": _BONE},
)

_DRAGON = _sprite(
    (
        "...........22222",
        ".........222222222",
        ".......222########22",
        "......221##++##111122",
        "....222###++#122222122",
        "..222221111222222222122",
        ".2##22222222111111222122",
        "2222222222111111111222122",
        "22222222111111111122222122",
        ".1**1**1**#####122222211122",
        "..**#**#*####122222211111122",
        "...*..*....#1222221111111222",
        "..........#12222111111112222",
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
    x = -2 + round(4 * motion.swing)
    y = 13 + round(sin(motion.flow * 2) - 2 * punch)
    draw.ellipse((-13, y + 6, x + 20, 62), _INK)
    draw.polygon((0, 37, 16, 42, 20, 52, 8, 53), "#8e3747")
    draw.line((0, 43, 8, 45, 14, 51), _EMBER, 2)
    for i in range(3):
        left = x + 4 * i
        tip = y - 2 - round(2 * motion.mids + sin(7 * motion.flow + i))
        draw.polygon((left - 3, y + 11, left, tip, left + 5, y + 4), _EMBER)
        draw.line((left, tip, left + 2, y + 2), _GOLD, 2)

    chin = y + 22 + round(4 * motion.mids)
    draw.polygon((x + 12, y + 10, x + 24, y + 12, x + 23, chin, x + 15, chin), _INK)
    draw.line((x + 14, y + 17, x + 16, chin, x + 22, chin), "#80364a", 2)
    draw.polygon(
        (x + 17, chin - 4, x + 19, chin - 4, x + 22, chin - 1, x + 17, chin - 1),
        "#fe4053",
    )
    draw.line((x + 18, chin - 1, x + 22, chin - 1), _BONE)
    draw.point(((x + 18, chin - 2), (x + 22, chin - 2)), _BONE)
    image.paste(_APE, (x, y), _APE)

    fist = 18 + round(21 * punch)
    knuckles = 41 - round(15 * punch + 2 * motion.mids)
    draw.circle((2, 35), 9, _COAL, _EMBER)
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

    draw.rounded_rectangle((fist - 5, knuckles - 5, fist, knuckles), 2, "#aa3f44", _INK)


def _dragon(image: Image.Image, draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Light branching back plates and open the lower jaw around the beam.

    Args:
        image: City scene receiving the head.
        draw: Drawing context for the neck, plates, lower jaw and claws.
        motion: Shared beat and band envelopes.
    """
    stomp = max(0, -motion.swing)
    x = 34 + round(6 * motion.swing)
    y = 17 + round(sin(2 * motion.flow + 2) + 4 * stomp)
    glow = (36 + round(90 * motion.bass), 197 + round(58 * motion.bass), 255)
    for i in range(3):
        root = x + 17 + i * 5
        edge = y + i * 8 - 2
        draw.polygon(
            (
                (root, edge + 6),
                (root - 2, edge - 2),
                (root + 2, edge + 1),
                (root + 3, edge - 5),
                (root + 5, edge - 2),
                (root + 5, edge),
                (root + 10, edge - 4),
                (root + 10, edge - 3),
                (root + 6, edge + 2),
                (root + 8, edge + 2),
                (root + 4, edge + 7),
            ),
            glow,
        )
        draw.line((root + 2, edge + 5, root + 4, edge + 2, root + 6, edge + 2), _REEF, 2)
        draw.line((root + 2, edge + 1, root + 3, edge - 3), "#4aeefa", 2)

    draw.polygon((x + 8, y + 5, x + 16, y, 66, 34, 67, 58, 47, 53, x + 10, y + 15), _DEEP)
    draw.line((x + 15, y + 1, x + 20, y + 5, 64, 34), "#15527a", 2)
    draw.line((x + 17, y + 11, 45, 36, 44, 43), _REEF, 2)
    draw.line((63, 34, 57, 34, 51, 38), _REEF, 2)

    jaw = y + 17 + round(2 * motion.mids + 2 * motion.bass)
    draw.polygon(
        (x + 3, y + 8, x + 15, y + 6, x + 14, y + 13, x + 5, jaw, x + 4, jaw - 3),
        _INK,
    )
    draw.line((x + 4, jaw, x + 8, jaw - 1, x + 17, y + 9), "#20577a", 4)
    draw.line((x + 7, jaw - 2, x + 8, jaw - 3, x + 10, jaw - 4), glow, 3)
    for tooth in (4, 6):
        row = jaw - tooth // 3
        draw.line((x + tooth, row, x + tooth, row - 1), _FOAM)

    image.paste(_DRAGON, (x, y), _DRAGON)

    wrist = 39 + round(9 * stomp)
    draw.line((60, 37, 54, wrist + 3, 41, wrist), _DEEP, 9)
    draw.line((55, wrist + 1, 51, wrist + 1, 47, wrist - 1, 40, wrist - 1), _REEF, 3)
    draw.line((45, wrist + 1, 49, wrist + 4, 54, wrist + 5), _REEF, 2)
    for claw in (37, 40, 44):
        draw.polygon(
            (
                (claw + 2, wrist - 2),
                (claw + 5, wrist - 2),
                (claw + 1, wrist + 2),
                (claw, wrist + 5),
                (claw, wrist),
            ),
            _FOAM,
        )

    charge = min(1.0, max(0.0, 1.7 * motion.bass - motion.bounce - motion.kick - 0.08))
    reach = round(27 * charge)
    if reach:
        source = (x + 6, (jaw + y + 9) // 2)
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
    cx, cy = (42, 26) if motion.beat % 2 else (41, 51)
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
