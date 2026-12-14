"""Small musical stories in a pasture and a kitchen."""

from __future__ import annotations

from math import cos, sin
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

from .pixels import sky, stars

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion

_INK = "#19132f"
_CREAM = "#fff3d5"


def _cow(draw: ImageDraw.ImageDraw, x: int, y: int, motion: AudioMotion) -> None:
    """Dangle a spotted cow in the beam with startled eyes and swinging hooves.

    Args:
        draw: Pasture canvas.
        x: Centre column.
        y: Belly row.
        motion: Current sound and timing cues.
    """
    tail = y - 4 - round(3 * sin(motion.flow * 5))
    draw.line((x - 7, y, x - 13, tail, x - 14, tail + 3), _CREAM)
    draw.circle((x - 14, tail + 3), 1, _INK)
    for leg in (-8, -4, 2, 6):
        toe = x + leg + round(motion.bounce * 2 * sin(leg + motion.flow * 7))
        draw.line((x + leg, y + 3, toe, y + 8), _CREAM, 2)
        draw.line((toe - 1, y + 8, toe + 1, y + 8), _INK, 2)

    draw.rounded_rectangle((x - 11, y - 5, x + 9, y + 5), 4, _CREAM, _INK)
    draw.ellipse((x - 9, y - 4, x - 4, y + 1), _INK)
    draw.ellipse((x - 3, y, x + 2, y + 4), _INK)
    draw.line((x + 4, y - 7, x + 2, y - 10), "#ffe070", 2)
    draw.line((x + 11, y - 7, x + 13, y - 10), "#ffe070", 2)
    draw.ellipse((x, y - 7, x + 15, y - 4), "#ff86a0", _INK)
    draw.rounded_rectangle((x + 2, y - 8, x + 13, y + 2), 3, "white", _INK)
    for eye in (x + 5, x + 10):
        draw.ellipse((eye - 1, y - 6, eye + 1, y - 3), _INK)
        draw.point((eye, y - 4), "white")

    draw.rounded_rectangle((x + 2, y - 2, x + 13, y + 3), 2, "#ff93a2", _INK)
    draw.point([(x + 5, y), (x + 10, y)], _INK)


def _saucer(draw: ImageDraw.ImageDraw, x: int, y: int, motion: AudioMotion) -> None:
    """Fly a glass-domed saucer with a curious pilot and chasing lamps.

    Args:
        draw: Pasture canvas.
        x: Saucer centre column.
        y: Height of the rim.
        motion: Current sound and timing cues.
    """
    draw.ellipse((x - 11, y - 13, x + 11, y + 6), "#2788ad", "#83ffff")
    draw.arc((x - 9, y - 11, x + 9, y + 4), 205, 260, "white", 2)
    pilot = x + round(2 * motion.swing)
    draw.ellipse((pilot - 6, y - 10, pilot + 6, y), "#91ff53", "#269647")
    for side in (-1, 1):
        eye = pilot + 3 * side
        draw.ellipse((eye - 1, y - 7, eye + 1, y - 4), _INK)

    draw.ellipse((x - 18, y - 3, x + 18, y + 5), "#51328b", "#240f52")
    draw.ellipse((x - 18, y - 3, x + 18, y + 2), "#ae91fa", "#f6d4ff")
    draw.line((x - 8, y + 5, x + 8, y + 5), "#7cffd5", 2)
    for i in range(7):
        lamp = "#fff3a2" if (i + motion.beat) % 3 else "#f33fa7"
        draw.circle((x - 15 + 5 * i, y), 1, lamp)


def alien_abduction(motion: AudioMotion) -> Image.Image:
    """Beam up a cow on each kick and scan the field between beats.

    Args:
        motion: Current sound and timing cues.

    Returns:
        A UFO, tractor beam and airborne cow.
    """
    image = sky("#0c0932", "#503585").copy()
    draw = ImageDraw.Draw(image)
    stars(draw, motion, 37)
    draw.circle((8, 10), 5, "#f7da86")
    draw.circle((10, 8), 4, "#19113e")
    draw.polygon((0, 36, 23, 45, 52, 30, 63, 34, 63, 63, 0, 63), "#123959")
    draw.rectangle((0, 43, 63, 63), "#115655")
    draw.rectangle((0, 32, 12, 43), "#aa3055")
    draw.polygon((-3, 33, 5, 24, 15, 33), _INK)
    draw.rectangle((3, 34, 9, 38), "#ffcb62")
    draw.line((6, 34, 6, 38), _INK)
    for x in range(1, 64, 8):
        draw.line((x, 40, x, 49), "#815277", 2)

    draw.line((0, 43, 63, 43), "#b67483", 2)
    draw.line((0, 47, 63, 47), "#b67483")
    for i in range(18):
        column, row = i * 23 % 64, 51 + i * 13 % 12
        draw.line((column - 1, row - 2, column, row, column + 1, row - 1), "#33986e")

    x = 32 + round(8 * sin(motion.flow * 0.96))
    y = 16 + round(2 * sin(motion.elapsed * 2) - motion.kick)
    cow = 32 + round((x - 32) * motion.bounce)
    power = round(85 * motion.bass + 64 * motion.kick)
    draw.ellipse((16, 52, 48, 60), (34, 105 + power, 113))
    for width in (16, 10, 5):
        draw.polygon(
            (x - 5, y + 3, x + 5, y + 3, 32 + width, 56, 32 - width, 56),
            (19, 114 - 3 * width + power // 2, 120 - width),
        )

    for i in range(10):
        phase = (i * 0.1 + motion.flow * 0.55) % 1
        draw.point(
            (round(32 + phase * (x - 32) + 9 * sin(i * 4)), round(55 - 33 * phase)),
            "#79ffda",
        )

    for i in range(3):
        phase = (motion.flow + i / 3) % 1
        centre = round(32 + phase * (x - 32))
        row = round(56 - phase * 33)
        spread = round(14 - 8 * phase)
        draw.ellipse(
            (centre - spread, row - 1, centre + spread, row + 1),
            outline=(40, 143 + power // 2, 148),
        )

    _cow(draw, cow, 48 - round(15 * motion.bounce + 3 * motion.bass), motion)
    _saucer(draw, x, y, motion)
    return image


def _toast(motion: AudioMotion) -> Image.Image:
    """Give a slice of toast sunglasses, butter and a singing mouth.

    Args:
        motion: Current sound and timing cues.

    Returns:
        A transparent sprite tilted in the direction of the beat.
    """
    bread = Image.new("RGBA", (32, 32))
    draw = ImageDraw.Draw(bread)
    draw.rounded_rectangle((5, 8, 26, 27), 3, "#bc5124", "#702636")
    draw.rounded_rectangle((2, 3, 29, 14), 5, "#d46728", "#702636")
    draw.rounded_rectangle((7, 9, 24, 24), 2, "#ffd27e")
    draw.rounded_rectangle((4, 5, 27, 14), 4, "#ffe49a")
    draw.rectangle((12, 5, 19, 8), "#fff264", "#ffa921")
    draw.line((13, 6, 17, 6), _CREAM)
    draw.line((4, 11, 27, 11), _INK, 2)
    for x in (7, 17):
        draw.rounded_rectangle((x, 11, x + 7, 16), 2, _INK)
        draw.line((x + 1, 14, x + 3, 12), "#6af3ff")
        draw.point((x + 5, 12), "#86a5ff")

    jaw = 21 + round(2 * motion.mids)
    draw.chord((12, 16, 19, jaw), 0, 180, _INK)
    draw.line((14, jaw - 1, 17, jaw - 1), "#ff4763")
    return bread.rotate(18 * motion.swing)


def disco_toast(motion: AudioMotion) -> Image.Image:
    """Pop a singing slice out of a startled chrome toaster on the kick.

    Args:
        motion: Current sound and timing cues.

    Returns:
        A colourful kitchen with airborne toast and crumbs.
    """
    image = sky("#208392", "#97ffe2").copy()
    draw = ImageDraw.Draw(image)
    for n in range(0, 65, 10):
        draw.line((n, 0, n, 51), "#5bc5bc")
        draw.line((0, n, 63, n), "#5bc5bc")

    draw.rectangle((0, 51, 63, 63), "#db7080")
    for y in (51, 57, 63):
        for x in range(-8 + (y % 4) * 4, 64, 16):
            draw.rectangle((x, y, x + 7, y + 5), "#ffe5bb")

    draw.ellipse((4, 53, 61, 60), "#924369")
    draw.line((48, 49, 57, 55, 64, 55), _INK, 2)
    draw.rounded_rectangle((14, 50, 49, 57), 2, _INK)
    draw.rounded_rectangle((9, 32, 54, 53), 5, "#9b2046", _INK)
    draw.rounded_rectangle((10, 32, 53, 41), 4, "#cff7ef", _INK)
    draw.rounded_rectangle((14, 34, 49, 37), 2, _INK)
    for i in range(10):
        angle = i * 2.4
        x = 32 + round((15 + motion.bounce * 12) * cos(angle))
        y = 34 - round(motion.bounce * (16 + 11 * sin(angle)))
        draw.rectangle((x, y, x + 1, y + 1), "#ffd157", "#ffac43")

    bread = _toast(motion)
    image.paste(
        bread,
        (16 + round(7 * motion.swing), 16 - round(17 * motion.bounce)),
        bread,
    )
    draw.rounded_rectangle((9, 37, 54, 55), 5, "#bf224b", _INK)
    draw.rounded_rectangle((11, 38, 51, 52), 4, "#f74153")
    draw.line((14, 39, 48, 39), "#ff9f84")
    for x in (21, 41):
        draw.circle((x, 46), 4, "white", _INK)
        draw.circle((x + round(motion.swing), 46 - round(2 * motion.bounce)), 2, _INK)
        draw.line((x - 3, 51, x + 2, 51), "#ff9c94")

    draw.ellipse((29, 46, 33, 48 + round(4 * motion.kick)), _INK)
    lever = 49 - round(10 * motion.kick)
    draw.line((55, lever, 59, lever), "#d6ebff", 3)
    draw.rounded_rectangle((57, lever - 2, 61, lever + 2), 2, _INK)
    return image
