"""A grey 2016 BMW 1 Series on a wet London high street at dusk."""

from __future__ import annotations

from functools import cache
from math import cos, sin, tau
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion

_INK = "#090b22"
_GOLD = "#ffbc60"
_LIGHT = "#fff4c4"
_HORIZON = 30


def _westminster(draw: ImageDraw.ImageDraw) -> None:
    """Light the clock face, spire and Parliament roofline.

    Args:
        draw: Skyline canvas.
    """
    draw.rectangle((9, 24, 29, 30), "#412351")
    for x in range(10, 30, 3):
        draw.line((x, 22, x, 27), "#412351")
        draw.line((x + 1, 26, x + 1, 28), _GOLD)

    draw.rectangle((14, 10, 22, 29), "#6d384d", _INK)
    draw.polygon((14, 10, 18, 2, 22, 10), "#291d49")
    draw.line((18, 1, 18, 6), _INK)
    draw.point((18, 1), _GOLD)
    draw.line((17, 6, 19, 6), _GOLD)
    for y in (10, 19):
        draw.line((13, y, 23, y), _INK)
        draw.line((14, y, 22, y), _GOLD)

    for x in (15, 17, 19, 21):
        draw.line((x, 20, x, 28), "#ed8b53")

    draw.circle((18, 14), 4, "#281633")
    draw.circle((18, 14), 3, _LIGHT)
    draw.line((18, 12, 18, 14, 20, 15), _INK)


def _terrace(draw: ImageDraw.ImageDraw, side: int) -> None:
    """Draw neon shop fronts and lit upstairs windows along one pavement.

    Args:
        draw: Street canvas.
        side: Direction from the vanishing point, -1 for left or 1 for right.
    """
    for near, width in ((4, 3), (7, 4), (11, 6), (17, 10), (27, 14)):
        x = 31 + side * near
        left = min(x, x + side * width)
        top = 28 - near * 3 // 4
        bottom = _HORIZON + near // (2 if side < 0 else 3)
        draw.rectangle((left, top, left + width, bottom), "#2e1d45", "#171330")
        draw.line((left, top, left + width, top), "#844880")
        draw.line((x, top + 1, x, bottom), "#5b335e")
        draw.rectangle((left + 1, top - 3, left + 2, top), "#171330")
        for column in range(left + 1, left + width - 1, 4):
            for row in range(top + 2, bottom - 7, 5):
                colour = _GOLD if (column + row) % 3 else "#774982"
                draw.rectangle((column, row, column + 1, row + 2), colour)
                draw.line((column, row + 3, column + 2, row + 3), "#642c52")

        shop = "#ff477e" if (near + side) % 3 else "#39dcff"
        draw.line((left, bottom - 6, left + width, bottom - 6), shop)
        draw.line((left, bottom - 5, left + width, bottom - 5), _INK)
        for column in range(left + 1, left + width, 3):
            draw.line((column, bottom - 4, column, bottom - 1), "#9a5381", 2)


@cache
def _street() -> Image.Image:
    """Build the skyline, terraced shops, pavements and double yellow lines.

    Returns:
        The shared background to copy before drawing.
    """
    image = Image.new("RGB", (64, 64))
    draw = ImageDraw.Draw(image)
    for y in range(_HORIZON):
        draw.line((0, y, 63, y), (30 + 7 * y, 24 + y * 3, 94 + y * 3))

    draw.circle((30, 7), 3, "#ffcbac")
    draw.circle((29, 6), 2, "#fff4d5")
    for x in range(0, 64, 4):
        roof = 20 + (x * 3 % 11) // 2
        draw.rectangle((x, roof, x + 3, 30), "#683f86")
        draw.line((x + 1, roof + 1, x + 1, 29), "#b16ca2")

    draw.circle((44, 16), 10, outline="#ffd1b4")
    draw.circle((44, 16), 9, outline="#bc438a")
    for i in range(8):
        angle = tau * i / 8
        draw.line(
            (44, 16, 44 + round(9 * cos(angle)), 16 + round(9 * sin(angle))),
            "#ed8cb6",
        )

    draw.line((39, 29, 44, 16, 48, 29), "#653780", 2)
    draw.circle((44, 16), 1, _LIGHT)
    _westminster(draw)

    for row in range(34):
        draw.line(
            (0, _HORIZON + row, 63, _HORIZON + row),
            (51 - row, 36 - row // 2, 102 - row),
        )

    for side, edge in ((-1, -21), (1, 101)):
        draw.polygon((31, _HORIZON, edge, 63, edge, _HORIZON), "#5f4c84")
        draw.line((31, _HORIZON, edge, 63), "#c9aece")
        for offset in (6, 15):
            draw.line((31, _HORIZON, edge - side * offset, 63), "#fcb231")

        _terrace(draw, side)

    return image


def _wet_road(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Move road markings, wet patches and street lights past the car.

    Args:
        draw: Street canvas.
        motion: Audio envelopes and travel time.
    """
    for i in range(42):
        distance = ((i * 0.37 + motion.flow * 0.32) % 1) ** 2
        col = 31 + round((i * 23 % 83 - 35) * distance)
        row = _HORIZON + round(34 * distance)
        tint = "#643365" if i % 2 else "#38458f"
        draw.line((col, row, col + round(3 * distance), row), tint)

    for i in range(7):
        depth = ((i + motion.flow * 2.2) % 7 / 7) ** 2
        x, y = 31 + round(21 * depth), _HORIZON + round(34 * depth)
        draw.line(
            (x, y, x + round(3 * depth), y + round(5 * depth)),
            "#d1d3fc",
            1 + round(depth),
        )

    for i in range(3):
        depth_px = 3 + 26 * ((i + motion.flow * 0.84) % 3 / 3) ** 2
        for side, slope in ((-1, 1.58), (1, 2.12)):
            x = 31 + side * round(depth_px * slope)
            y = _HORIZON + round(depth_px)
            bulb = x - side * round(0.22 * depth_px)
            top = _HORIZON - round(0.58 * depth_px)
            draw.line((x, y, x, top + 2, bulb, top), "#596287")
            draw.line((x + side, y, x + side, top + 2), _INK)
            draw.circle((bulb, top), round(depth_px / 9), "#bc555c")
            draw.circle((bulb, top), round(depth_px / 16), _GOLD)
            draw.line((bulb - 1, top, bulb + 1, top), _LIGHT)

            for j in range(0, round(0.48 * depth_px), 2):
                col = bulb + side * (j // 3)
                draw.line((col, y + j, col + 1, y + j), "#be6254")


@cache
def _double_decker() -> Image.Image:
    """Draw an oncoming red bus with an amber destination display.

    Returns:
        The full sprite with a transparent surround.
    """
    bus = Image.new("RGBA", (24, 38))
    draw = ImageDraw.Draw(bus)
    draw.rectangle((3, 31, 6, 37), _INK)
    draw.rectangle((17, 31, 20, 37), _INK)
    draw.rounded_rectangle((1, 0, 22, 34), 3, "#ff122a")
    draw.line((3, 0, 20, 0), "#ff715a")
    for y in (3, 19):
        draw.rounded_rectangle((4, y, 19, y + 7), 1, _INK)
        draw.rectangle((5, y + 1, 18, y + 5), "#323057")
        draw.line((4, y + 1, 19, y + 1), "#ffe4ac", 2)
        draw.line((12, y, 12, y + 7), _INK)
        for x in (6, 15):
            draw.line((x, y + 2, x, y + 5), _GOLD)

    draw.rectangle((4, 12, 19, 16), _INK)
    draw.line((5, 14, 13, 14), _GOLD, 2)
    draw.rectangle((16, 13, 18, 15), outline=_GOLD)
    draw.line((9, 32, 14, 32), _INK, 2)
    for x in (4, 19):
        draw.circle((x, 30), 2, _GOLD)
        draw.circle((x, 30), 1, "white")

    return bus


def _bus(image: Image.Image, motion: AudioMotion) -> None:
    """Pass a double-decker on the opposite side of the centre line.

    Args:
        image: Street scene.
        motion: Midrange-driven travel clock.
    """
    distance = 2 + 36 * ((motion.flow / 6 + 0.34) % 1) ** 2
    width = round(distance)
    x, y = 31 + round(1.48 * distance), _HORIZON + width
    bus = _double_decker().resize((width, round(1.58 * distance)), Image.Resampling.BOX)

    draw = ImageDraw.Draw(image)
    for side in (-1, 1):
        col = x + side * round(0.31 * distance)
        draw.line((col, y, col + width // 3, y + width // 2), "#886489", 2)
        draw.line((col, y, col + width // 6, y + width // 4), "#ffdca2")

    image.paste(bus, (x - width // 2, y - bus.height), bus)


def _rear_window(draw: ImageDraw.ImageDraw, x: int, y: int, flow: float) -> None:
    """Draw the roof spoiler, pillars and a passing light on the tinted glass.

    Args:
        draw: Street canvas.
        x: Column of the rear badge.
        y: Row of the rear badge.
        flow: Midrange-driven travel time.
    """
    draw.line((x, y - 12, x, y - 9), "#45465b")
    draw.polygon(
        (x - 16, y + 1, x - 10, y - 10, x + 10, y - 10, x + 16, y + 1),
        "#696a7b",
        _INK,
    )
    draw.polygon((x - 12, y - 3, x - 10, y - 8, x + 10, y - 8, x + 12, y - 3), "#15192d")
    draw.line((x - 9, y - 10, x + 9, y - 10), "#c3c1cb")
    draw.line((x - 10, y - 9, x + 10, y - 9), "#46495a")
    draw.line((x - 4, y - 9, x + 4, y - 9), "#ed2742")

    glint = round(6 * sin(3 * flow))
    draw.polygon((x - 10, y - 7, x + 5, y - 7, x - 11, y - 4), "#424460")
    draw.line((x + glint + 3, y - 7, x + glint, y - 4), "#767794")
    for side in (-1, 1):
        rest = x + side * 6
        draw.rectangle((rest - 1, y - 5, rest + 1, y - 4), _INK)
        draw.line((x + side * 13, y - 4, x + side * 15, y - 4), "#777885", 2)
        draw.line((x + side * 10, y - 8, x + side * 13, y - 3), "#999ba5")

    draw.line((x, y - 3, x + 2, y - 4, x + 8, y - 4), "#030718")


def _bmw(draw: ImageDraw.ImageDraw, motion: AudioMotion) -> None:
    """Rock a 2016 five-door 1 Series above the reflections of its rear lights.

    Args:
        draw: Wet road canvas.
        motion: Beat, kick and bass cues.
    """
    x = 22 + round(1.5 * sin(motion.flow * 1.4) + motion.swing)
    y = 43 - round(2 * motion.bounce)
    glow = round(125 * motion.bass)

    draw.ellipse((x - 17, 54, x + 17, 59), "#14102c")
    for side in (-1, 1):
        wheel = x + side * 14
        centre = x + side * 12
        draw.rounded_rectangle((wheel - 2, 49, wheel + 2, 58), 1, "#060819")
        draw.line((wheel + side, 53, wheel + side, 57), "#201d30")

        for row in range(58, 64):
            shine = (row - int(motion.flow * 8)) % 4
            half = 4 + round(motion.bass * 2) - shine // 2
            draw.line((centre - half, row, centre + half, row), (75 + glow, 18, 93))
            draw.line(
                (centre - half + 2, row, centre + half - 2, row),
                (103 + glow, 32, 70 + shine * 15),
            )

    _rear_window(draw, x, y, motion.flow)
    draw.rounded_rectangle((x - 16, y - 1, x + 16, y + 11), 4, "#626370", _INK)
    draw.rounded_rectangle((x - 11, y - 2, x + 11, y + 4), 3, "#878795", "#303144")
    draw.line((x - 12, y - 2, x + 12, y - 2), "#b8bac5")
    draw.line((x - 10, y - 1, x + 10, y - 1), "#676777", 2)
    draw.line((x - 13, y + 5, x + 13, y + 5), "#a7a7b0")
    draw.line((x - 12, y + 10, x + 12, y + 10), "#323548", 2)
    draw.line((x - 10, y + 9, x + 10, y + 9), "#b1b0bd")

    for side in (-1, 1):
        edge = x + side * 15
        draw.line((edge, y + 4, edge, y + 8), "#ad627f" if side < 0 else "#477793")
        draw.line((edge - side, y + 4, edge - side * 2, y + 9), "#777783")
        draw.line((edge - side, y + 3, edge - side * 3, y + 3), "#b4aebb")
        draw.line((edge - side, y + 6, edge - side * 5, y + 6), "#cc183b")

        inner = x + side * 7
        draw.line((edge - side, y - 2, edge - side * 3, y - 2), "#43172a")
        draw.line((edge, y - 1, inner + side, y - 1), "#651531")
        draw.line((edge, y + 1, inner, y + 1), "#460f21", 3)
        draw.line((edge - side, y - 1, edge, y + 2, inner + side, y + 2), "#ff1c38")
        draw.line((edge - side, y, inner, y), (255, 24 + glow, 52 + glow // 3))
        draw.point((edge - side * 4, y), "#be2238")
        draw.point((edge - side * 4, y + 2), "#be2238")
        draw.point((inner, y + 2), "#878795")

    draw.circle((x, y), 2, _INK)
    draw.point(((x - 1, y - 1), (x + 1, y + 1), (x - 1, y), (x + 1, y)), "#008ffe")
    draw.point(((x + 1, y - 1), (x - 1, y + 1), (x, y - 1), (x, y + 1)), "white")

    draw.polygon((x - 7, y + 8, x - 5, y + 5, x + 5, y + 5, x + 7, y + 8), "#29283f")
    draw.rectangle((x - 5, y + 6, x + 5, y + 7), "#ffdb46")
    for offset in (-4, -3, -1, 1, 3, 4):
        draw.point((x + offset, y + 6), "#6d4331")

    length = round(7 * motion.kick)
    for tip in (x - 11, x - 7):
        draw.circle((tip, y + 11), 1, _INK, "#c7c5cf")
        if length:
            draw.polygon(
                (tip - 1, y + 12, tip, y + 12 + length, tip + 1, y + 12),
                "#27bfff",
            )
            draw.line((tip, y + 12, tip, y + 12 + length // 2), "#deffff")


def london_drive(motion: AudioMotion) -> Image.Image:
    """Drive a grey 1 Series down a rain-slick London street.

    Args:
        motion: Current audio envelopes and travel clock.

    Returns:
        A native-resolution chase view from the left lane.
    """
    image = _street().copy()
    draw = ImageDraw.Draw(image)

    for i in range(16):
        angle = tau * i / 16 + motion.flow * 0.18
        x, y = 44 + round(10 * cos(angle)), 16 + round(10 * sin(angle))
        if y < _HORIZON - abs(x - 31) * 0.8 - 3:
            draw.point((x, y), (255, 61 + round(180 * motion.treble), 141))

    _wet_road(draw, motion)
    _bus(image, motion)
    _bmw(draw, motion)
    return image
