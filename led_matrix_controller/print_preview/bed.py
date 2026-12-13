"""Prepare 64x64 print-bed frames away from the panel's refresh loop."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray

PARK_FRAMES = 10
SWEEP_FRAMES = 28
VISIBLE_SHADE = 28
AMBER = (252, 160, 55)
GREEN = (46, 238, 166)


def bed(back: int, fraction: float, *, finished: bool) -> Image.Image:
    """Draw the gridded build plate, contact shadow and inset status strip.

    Args:
        back: Projected rear edge of the plate.
        fraction: Fraction of the file read.
        finished: Whether OctoPrint confirmed this job succeeded.

    Returns:
        Stationary RGB background for the job.
    """
    image = Image.new("RGB", (64, 64), "#020305")
    draw = ImageDraw.Draw(image)
    for left in (8, 49):
        draw.rectangle((left, 58, left + 6, 60), "#1e2734")

    draw.rectangle((3, 54, 60, 58), "#18283a")
    draw.polygon([(7, back), (56, back), (61, 54), (2, 54)], "#172231")
    for i in range(1, 8):
        x = round(7 + 49 * i / 8)
        draw.line((x, back, round(2 + 59 * i / 8), 54), "#213245")
        y = round(back + (54 - back) * i / 8)
        edge = 7 - round(5 * i / 8)
        draw.line((edge, y, 63 - edge, y), "#213245")

    draw.line((2, 54, 7, back, 56, back, 61, 54), "#40536a")
    draw.line((2, 54, 61, 54), "#74869b")
    draw.line((6, 58, 57, 58), "#344454")
    draw.line((8, 56, 55, 56), "#2c3947")
    if width := round(48 * fraction):
        draw.line((8, 56, 7 + width, 56), GREEN if finished else AMBER)

    rows, cols = np.ogrid[:64, :64]
    fade = 0.48 + 0.52 * np.clip((rows - back) / (53 - back), 0, 1)
    shadow = np.maximum(0, 1 - ((cols - 31.5) / 23) ** 2 - ((rows - 50) / 5) ** 2)

    return Image.fromarray(
        np.uint8(np.asarray(image) * (fade * (1 - 0.78 * shadow))[:, :, None]),
    )


def carriage(
    plate: Image.Image,
    model: Image.Image,
    point: tuple[int, int],
) -> Image.Image:
    """Layer the carriage rails behind the part and the nozzle over its surface.

    Args:
        plate: Background with the current progress strip.
        model: Transparent shaded extrusion layer.
        point: Screen coordinates of the nozzle tip.

    Returns:
        RGB frame with the projected printhead.
    """
    x, y = point
    rail = y - 6
    image = plate.copy()
    draw = ImageDraw.Draw(image)
    for left in (3, 59):
        draw.line((left, 2, left, 50), "#44576c")
        draw.line((left + 1, 2, left + 1, 50), "#21303f")

    draw.line((2, rail, 61, rail), "#67798c")
    draw.line((2, rail + 1, 61, rail + 1), "#263244")
    for left in (2, 59):
        draw.rectangle((left, rail - 1, left + 2, rail + 2), "#4a5f71")

    image.paste(model, mask=model)
    draw.rectangle((x - 3, y - 8, x + 3, y - 4), "#121929", "#ff7227")
    draw.line((x - 3, y - 8, x + 3, y - 8), AMBER)
    draw.line((x - 1, y - 6, x + 1, y - 6), "#88fff5")
    draw.line((x - 2, y - 3, x + 2, y - 3), "#8496ad")
    draw.line((x - 1, y - 2, x + 1, y - 2), AMBER)
    draw.point((x, y - 1), "#ffec83")
    draw.point((x, y), "#fff6c8")

    return image


def sweep(shade: NDArray[np.uint8]) -> list[tuple[int, int]]:
    """Trace the visible upper edge of the current deposit with a stylised head.

    Args:
        shade: Shaded model at the last confirmed file position.

    Returns:
        One eased sweep across visible columns, or a parked head before deposition.
    """
    visible = shade > VISIBLE_SHADE
    rows, cols = np.nonzero(visible)
    if not len(cols):
        return [(58, 10)]

    top = rows.min()
    near = cols[rows <= top + max(4, (rows.max() - top) * 0.34)]
    left, right = int(near.min()), int(near.max())
    points = []
    for index in range(SWEEP_FRAMES):
        phase = math.sin(math.tau * index / SWEEP_FRAMES)
        x = round((left + right) / 2 + (right - left) * 0.44 * phase)
        column = visible[:, x - 1 : x + 2].any(axis=1)
        y = min(int(column.argmax()), top + 4) if column.any() else top
        points.append((x, max(9, y - 1)))

    return points


def filament_palette(colour: tuple[int, int, int]) -> NDArray[np.uint8]:
    """Map native lighting levels to the selected filament.

    Args:
        colour: RGB highlight colour.

    Returns:
        An RGBA lookup table with transparent background and antialiased edges.
    """
    # Deepen the shadow side of the filament and reserve white for specular edges.
    stops = [0, 65, 118, 171, 206, 255]
    rgb = np.array(colour)
    white = np.full(3, rgb.max())
    colours = np.array([
        rgb * 0,
        rgb * 0.22,
        rgb * 0.55,
        rgb,
        rgb * 0.3 + white * 0.7,
        white,
    ])
    palette = np.stack(
        [np.interp(np.arange(256), stops, values) for values in colours.T],
        axis=1,
    )
    alpha = np.clip(np.arange(256) * 6 - 60, 0, 255)

    return np.column_stack((palette, alpha)).astype(np.uint8)


def park_head(
    plate: Image.Image,
    model: Image.Image,
    point: tuple[int, int],
) -> list[Image.Image]:
    """Slide the head clear and fade the gantry before the first turn.

    Args:
        plate: Completed print bed.
        model: Shaded final part in the build orientation.
        point: Nozzle position at the top of the model.

    Returns:
        The one-off parking sequence.
    """
    frames = []
    x, y = point
    still = plate.copy()
    still.paste(model, mask=model)
    for index in range(PARK_FRAMES):
        park = min(1, index / 7)
        tip = (round(x + (58 - x) * park), round(y + (10 - y) * park))
        image = carriage(plate, model, tip)
        frames.append(Image.blend(image, still, max(0, (index - 6) / 4)))

    return frames


def fit(image: Image.Image, size: int) -> NDArray[np.uint8]:
    """Centre a prepared scene at the selected size.

    Args:
        image: Full-panel RGB image.
        size: Percentage of the panel to fill.

    Returns:
        Opaque panel pixels.
    """
    side = round(64 * size / 100)
    offset = (64 - side) // 2

    canvas = Image.new("RGBA", (64, 64), "black")
    canvas.paste(
        image.resize((side, side), Image.Resampling.LANCZOS),
        (offset, offset),
    )

    return np.array(canvas)


def prepare_frames(
    directory: Path,
    position: int,
    fraction: float,
    colour: tuple[int, int, int],
    size: int,
    *,
    finished: bool,
) -> tuple[NDArray[np.uint8], ...]:
    """Select only deposited geometry and prepare a sweep or a single park and orbit.

    Args:
        directory: Confirmed run's immutable local assets.
        position: Last byte position confirmed by OctoPrint.
        fraction: Fraction of the job file read.
        colour: Owner's selected filament highlight colour.
        size: Percentage of the panel to fill.
        finished: Whether this exact run completed successfully.

    Returns:
        RGBA frames ready to send to the compositor.

    Raises:
        OSError: A run asset is unavailable.
        ValueError: The selected asset is invalid.
    """  # ruff: ignore[docstring-extraneous-exception] — NumPy propagates file I/O errors.
    build = np.load(directory / "build.npy", mmap_mode="r")
    index = int(np.searchsorted(build["offset"], position, side="right")) - 1
    stage = build[index]
    plate = bed(int(stage["back"]), fraction, finished=finished)

    lookup = filament_palette(colour)
    model = Image.fromarray(lookup[stage["shade"]])
    points = sweep(stage["shade"])
    if not finished:
        return tuple(fit(carriage(plate, model, point), size) for point in points)

    frames = park_head(plate, model, points[0])
    orbit = np.load(directory / "turn.npy")
    if not len(orbit) or orbit.shape[1:] != (64, 64):
        raise ValueError("Invalid finished model")

    for shade in orbit:
        image = plate.copy()
        model = Image.fromarray(lookup[shade])
        image.paste(model, mask=model)
        frames.append(image)

    return tuple(fit(image, size) for image in frames)
