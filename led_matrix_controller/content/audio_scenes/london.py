"""A grey 2016 BMW 1 Series on a wet London high street at dusk."""

from __future__ import annotations

from bisect import bisect_right
from datetime import datetime
from functools import cache, lru_cache
from math import cos, sin, tau
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

import numpy as np
from PIL import Image, ImageDraw
from utils.config import SETTINGS
from utils.const import ASSETS_DIRECTORY

if TYPE_CHECKING:
    from content.audio_motion import AudioMotion

_INK = "#090b22"
_GOLD = "#ffbc60"
_LIGHT = "#fff4c4"
_HORIZON = 30
_LONDON = ZoneInfo("Europe/London")
_RUN_LENGTH = 17.0
_AMBULANCE = 3
_SHADOW_ROWS = 2
_REFLECTIONS = (
    (246, 166, 72),  # Black cab
    (244, 55, 71),  # Route 15 double-decker
    (255, 88, 58),  # Royal Mail van
    (60, 170, 255),  # Ambulance
    (38, 212, 177),  # Classic Mini
    (241, 118, 177),  # Ice cream van
)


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


@lru_cache(maxsize=1)
def _clock_hands(hour: int, minute: int) -> Image.Image:
    """Shade neighbouring LEDs so the hands can move between whole pixels.

    Args:
        hour: Hour in London on a 24-hour clock.
        minute: Minute within the hour.

    Returns:
        A seven-pixel square opacity mask for the illuminated dial.
    """
    scale = 9
    centre = 7 * scale // 2
    mask = Image.new("L", (7 * scale, 7 * scale))
    draw = ImageDraw.Draw(mask)
    hour_angle = tau * (hour % 12 + minute / 60) / 12
    minute_angle = tau * minute / 60

    for angle, length, width in ((hour_angle, 2, 11), (minute_angle, 3.25, 9)):
        x = centre + round(length * scale * sin(angle))
        y = centre - round(length * scale * cos(angle))
        draw.line((centre, centre, x, y), 255, width)

    draw.circle((centre, centre), scale // 2, 255)
    return mask.resize((7, 7), Image.Resampling.BOX)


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
def load_traffic_sprites() -> tuple[Image.Image, ...]:
    """Decode and cache the bottom-aligned sprites in reflection order.

    Returns:
        Transparent vehicle images at their native resolution.
    """
    with Image.open(ASSETS_DIRECTORY / "images" / "london-traffic.png") as sheet:
        width = sheet.width // len(_REFLECTIONS)
        return tuple(
            sheet.crop((x, 0, x + width, sheet.height))
            for x in range(0, sheet.width, width)
        )


@lru_cache(maxsize=2)
def _traffic_run(seed: int) -> tuple[list[int], list[float]]:
    """Shuffle each group of vehicles and vary the times they enter the street.

    Args:
        seed: Controller seed plus the group number on the travel clock.

    Returns:
        Vehicle indices and the boundaries of their passes in travel time.
    """
    rng = np.random.default_rng(seed)
    count = len(_REFLECTIONS)
    order = [int(index) for index in rng.permutation(count)]

    # Swapping the first two leaves the last vehicle predictable at the next join.
    if seed and order[0] == np.random.default_rng(seed - 1).permutation(count)[-1]:
        order[0], order[1] = order[1], order[0]

    interval = _RUN_LENGTH / count
    starts = [interval * (i + rng.uniform(-0.1, 0.1)) for i in range(1, count)]
    return order, [0.0, *starts, _RUN_LENGTH]


def _passing_vehicle(flow: float) -> tuple[int, float]:
    """Find the same vehicle and position whenever a frame is drawn again.

    Args:
        flow: Travel time, advancing faster with the midrange.

    Returns:
        Vehicle index and progress from the horizon to the edge of the display.
    """
    run, position = divmod(flow, _RUN_LENGTH)
    order, times = _traffic_run(SETTINGS.rng_seed + int(run))
    slot = bisect_right(times, position) - 1

    return order[slot], (position - times[slot]) / (times[slot + 1] - times[slot])


def _reflections(
    image: Image.Image,
    vehicle: int,
    x: int,
    y: int,
    width: int,
    phase: int,
) -> None:
    """Break up the coloured reflection and headlight streaks on the wet road.

    Args:
        image: Street scene.
        vehicle: Index of the approaching vehicle.
        x: Centre of the grille.
        y: Row just below the tyres.
        width: Projected vehicle width.
        phase: Ripple offset during the pass.
    """
    draw = ImageDraw.Draw(image, "RGBA")
    for row in range(min(64 - y, round(width * 0.63))):
        depth = row / width
        centre = x + round(row * 0.5)
        half = round((0.43 - abs(depth - 0.15) * 0.25) * width)
        line = (centre - half, y + row, centre + half, y + row)
        if row < _SHADOW_ROWS:
            draw.line(line, (10, 9, 28, 180))
        elif (row + phase) % 3:
            draw.line(line, (*_REFLECTIONS[vehicle], round(84 * (1 - depth * 1.5))))

        glow = round(0.075 * width * (1.2 - depth))
        alpha = round((1 - depth * 1.2) * (118 if (row + phase) % 4 == 0 else 212))
        for side in (-1, 1):
            col = x + round(side * 0.30 * width + row * 0.59)
            draw.line(
                (col - glow, y + row, col + glow, y + row),
                (255, 188, 112, alpha // 2),
            )
            draw.point((col, y + row), (255, 251, 193, alpha))


def _traffic(image: Image.Image, motion: AudioMotion) -> None:
    """Approach in the opposite lane and sweep out past the right edge.

    Args:
        image: Street scene.
        motion: Midrange-driven travel clock.
    """
    vehicle, progress = _passing_vehicle(motion.flow)
    sprite = load_traffic_sprites()[vehicle]
    if vehicle == _AMBULANCE:
        sprite = sprite.copy()
        draw = ImageDraw.Draw(sprite)
        left, right = "#5feeff", "#2075ca"
        if int(progress * 6) % 2:
            left, right = right, left

        draw.line((4, 6, 6, 6), left)
        draw.line((12, 6, 14, 6), right)

    width = round(3 + 26 * progress + 18 * progress**8)
    height = round(width * sprite.height / sprite.width)
    x = 31 + round(1.19 * width + 0.15 * max(0, width - sprite.width))
    y = _HORIZON + width
    _reflections(image, vehicle, x, y, width, int(progress * 54))

    scaled = sprite.resize((width, height), Image.Resampling.NEAREST)
    image.paste(scaled, (x - width // 2, y - height), scaled)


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
    now = datetime.now(_LONDON)
    draw.bitmap((15, 11), _clock_hands(now.hour, now.minute), fill=_INK)

    for i in range(16):
        angle = tau * i / 16 + motion.flow * 0.18
        x, y = 44 + round(10 * cos(angle)), 16 + round(10 * sin(angle))
        if y < _HORIZON - abs(x - 31) * 0.8 - 3:
            draw.point((x, y), (255, 61 + round(180 * motion.treble), 141))

    _wet_road(draw, motion)
    _traffic(image, motion)
    _bmw(draw, motion)
    return image
