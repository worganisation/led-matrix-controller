"""Prepare one orthographic view of the Prusa, its moving bed and the deposit."""

from __future__ import annotations

from functools import cache
from itertools import starmap
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from print_preview.render import Projection
from print_preview.timeline import PARKED, build_window, coordinates

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray
    from print_preview.timeline import Timeline

PARK_FRAMES = 10
AMBER = (252, 160, 55)
GREEN = (46, 238, 166)
POST = 1.14
POST_FACE = "#516782"
POST_EDGE = "#21364a"

Rail = tuple[tuple[int, int], tuple[int, int]]


def plate(view: Projection) -> Image.Image:
    """Draw the plate centred on the same origin and axes as the model.

    Args:
        view: Projection from the print worker.

    Returns:
        The gridded plate with transparent surroundings for Y travel.
    """
    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    corners = list(starmap(view.point, ((-1, 1), (1, 1), (1, -1), (-1, -1))))
    for drop in (3, 2, 1):
        draw.polygon([(x, y + drop) for x, y in corners], "#23394f")

    draw.polygon(corners, "#101a29")
    for index in range(-3, 4):
        coord = index / 4
        draw.line([view.point(coord, -1), view.point(coord, 1)], "#1d3044")
        draw.line([view.point(-1, coord), view.point(1, coord)], "#1d3044")

    draw.line([*corners, corners[0]], "#364f69")
    draw.line(corners[1:3], "#536d87")
    draw.line(corners[2:], "#8597ac")

    return image


def strip_width(fraction: float) -> int:
    """Quantise confirmed file progress to the amber indicator.

    Args:
        fraction: Portion of the G-code read by OctoPrint.

    Returns:
        Number of illuminated pixels at full size.
    """
    return round(48 * fraction)


def base(view: Projection, fraction: float, *, finished: bool) -> Image.Image:
    """Place the Y guides, fixed chassis and progress indicator under the plate.

    Args:
        view: Shared orthographic projection.
        fraction: Fraction of the job file read.
        finished: Whether the job succeeded.

    Returns:
        Stationary RGB background.
    """
    image = Image.new("RGB", (64, 64))
    draw = ImageDraw.Draw(image)
    for side in (-0.87, 0.87):
        ends = [view.point(x, side, -5) for x in (-1, 1)]
        draw.line(ends, "#192635", width=3)
        draw.line([(x, y - 1) for x, y in ends], "#374b60")
        for x, y in ends:
            draw.rectangle((x - 1, y + 1, x + 1, y + 3), "#263348")

    for rail in (-0.63, 0.63):
        ends = [view.point(rail, y, -4) for y in (-1, 1)]
        draw.line(ends, "#475b71")
        draw.line([(x, y + 1) for x, y in ends], "#202b3d")

    draw.line((8, 60, 55, 60), "#2c3947")
    if width := strip_width(fraction):
        draw.line((8, 60, 7 + width, 60), GREEN if finished else AMBER)

    return image


def upright(draw: ImageDraw.ImageDraw, view: Projection, side: float) -> tuple[int, int]:
    """Draw a fixed post and its foot at the given side of the bed.

    Args:
        draw: Scene drawing surface.
        view: Projection shared with the bed.
        side: Signed distance from the centre in half-bed widths.

    Returns:
        Attachment point for the top beam.
    """
    top = view.base - POST * view.xy - 3
    x, y = view.point(side, 0, top)
    foot = view.point(side, 0, -3)[1]
    draw.rectangle((x - 1, foot - 1, x + 1, foot + 1), "#384c62")
    draw.line((x, y + 2, x, foot), POST_FACE)
    draw.line((x + 1, y + 2, x + 1, foot), POST_EDGE)

    return x, y


def gantry(draw: ImageDraw.ImageDraw, beam: Rail, ends: Rail) -> None:
    """Draw the top beam and carriage rail in front of the print.

    Args:
        draw: Scene drawing surface.
        beam: Attachment points at the tops of the uprights.
        ends: Projected left and right ends of the carriage rail.
    """
    draw.line(beam, "#26394c", width=2)
    draw.line([(x, y - 1) for x, y in beam], "#42566c")
    for x, y in beam:
        draw.line((x, y, x + 1, y), "#8ba4b9")
        draw.point((x, y + 1), POST_FACE)
        draw.point((x + 1, y + 1), POST_EDGE)

    draw.line([(x, y + 1) for x, y in ends], "#27384d")
    draw.line(ends, "#8297ad")
    for x, y in ends:
        draw.rectangle((x - 1, y - 1, x + 1, y + 2), "#4f657d")
        draw.point((x, y), "#adbece")


def nozzle(draw: ImageDraw.ImageDraw, tip: tuple[int, int]) -> None:
    """Draw the angled carriage housing and brass nozzle.

    Args:
        draw: Scene drawing surface.
        tip: Projected endpoint of an actual deposition move.
    """
    x, y = tip
    draw.polygon(
        [(x - 3, y - 8), (x + 1, y - 7), (x + 1, y - 3), (x - 3, y - 4)],
        "#151e32",
        "#ff7427",
    )
    draw.polygon(
        [(x + 2, y - 7), (x + 3, y - 8), (x + 3, y - 4), (x + 2, y - 3)],
        "#a63b14",
    )
    draw.line((x - 3, y - 8, x, y - 9, x + 3, y - 8, x + 1, y - 7), AMBER)
    draw.line((x - 2, y - 6, x, y - 6), "#88fff5")
    draw.line((x - 2, y - 3, x + 2, y - 3), "#8496ad")
    draw.line((x - 1, y - 2, x + 1, y - 2), AMBER)
    draw.point((x, y - 1), "#ffec83")
    draw.point((x, y), "#fff6c8")


class PanelPose(NamedTuple):
    """Bed offset, nozzle pixel and rail endpoints in one panel view."""

    slide: tuple[int, int]
    tip: tuple[int, int]
    rail: Rail


def project(view: Projection, pose: tuple[float, float, float]) -> PanelPose:
    """Round the carriage and plate once to the physical LED grid.

    Args:
        view: Shared printer projection.
        pose: Carriage X, commanded Y and projected Z lift.

    Returns:
        The positions needed to draw this motion sample.
    """
    x, y, lift = pose
    slide = (-round(y * view.yx), -round(y * view.yy))
    rail = (view.point(-POST, 0, lift + 6), view.point(POST, 0, lift + 6))

    return PanelPose(slide, view.point(x, 0, lift), rail)


def scene(
    view: Projection,
    bed: Image.Image,
    model: Image.Image,
    pose: PanelPose,
    fraction: float,
    *,
    finished: bool = False,
    fade: float = 0,
) -> Image.Image:
    """Draw the part in front of the left post and behind the rest of the frame.

    Args:
        view: Projection from the print worker.
        bed: Centred plate.
        model: Deposited material in its centred pose.
        pose: Projected printer positions.
        fraction: Fraction of the file read.
        finished: Whether this print succeeded.
        fade: Fraction of the printer frame to hide during parking.

    Returns:
        RGB scene with a stationary progress indicator.
    """
    image = base(view, fraction, finished=finished)
    image.paste(bed, pose.slide, bed)

    clear = None
    if fade:
        clear = image if fade == 1 else image.copy()
        clear.paste(model, pose.slide, model)
        if fade == 1:
            return clear

    draw = ImageDraw.Draw(image)
    left = upright(draw, view, -POST)
    image.paste(model, pose.slide, model)
    right = upright(draw, view, POST)
    gantry(draw, (left, right), pose.rail)
    nozzle(draw, pose.tip)

    return Image.blend(image, clear, fade) if clear else image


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


def fit(image: Image.Image, size: int) -> NDArray[np.uint8]:
    """Centre a prepared scene at the selected size.

    Args:
        image: RGB scene or cropped model.
        size: Percentage of the panel to fill.

    Returns:
        Panel pixels with unlit areas transparent.
    """
    side = round(64 * size / 100)
    offset = (64 - side) // 2

    canvas = Image.new("RGBA", (64, 64))
    canvas.paste(
        ImageOps.pad(image, (side, side), method=Image.Resampling.LANCZOS),
        (offset, offset),
    )

    pixels = np.array(canvas)
    pixels[~pixels[:, :, :3].any(axis=-1)] = 0

    return pixels


def load_orbit(directory: Path) -> NDArray[np.uint8]:
    """Read a single turn of the verified job's complete geometry.

    Args:
        directory: Current print's assets.

    Returns:
        Grayscale panel frames in rotation order.

    Raises:
        OSError: The model is missing.
        ValueError: Its frame data is invalid.
    """  # ruff: ignore[docstring-extraneous-exception] — NumPy propagates file I/O errors.
    orbit: NDArray[np.uint8] = np.load(directory / "turn.npy")
    if orbit.dtype != np.uint8 or orbit.shape[1:] != (64, 64) or not len(orbit):
        raise ValueError("Invalid finished model")

    return orbit


def spinning_frames(
    directory: Path,
    colour: tuple[int, int, int],
    size: int,
) -> tuple[NDArray[np.uint8], ...]:
    """Centre the whole model with a fixed scale across all angles.

    Args:
        directory: Current print's assets.
        colour: Selected filament highlight colour.
        size: Percentage of the panel to fill.

    Returns:
        Compositable frames for one full rotation.

    Raises:
        OSError: The model is missing.
        ValueError: The model is empty or invalid.
    """  # ruff: ignore[docstring-extraneous-exception] — NumPy propagates file I/O errors.
    orbit = load_orbit(directory)
    bounds = Image.fromarray(orbit.max(axis=0)).getbbox()
    if bounds is None:
        raise ValueError("Empty model")

    palette = filament_palette(colour)[:, :3]
    return tuple(
        fit(Image.fromarray(palette[shade]).crop(bounds), size) for shade in orbit
    )


def finished_frames(
    directory: Path,
    view: Projection,
    bed: Image.Image,
    lookup: NDArray[np.uint8],
    pose: tuple[float, float, float],
) -> list[Image.Image]:
    """Lift the nozzle, slide it clear and centre the plate before the orbit.

    Args:
        directory: Current print's assets.
        view: Common panel projection.
        bed: Centred build plate.
        lookup: Filament palette.
        pose: Endpoint of the final extrusion.

    Returns:
        Parking sequence followed by one turn of the finished model.

    Raises:
        OSError: The finished model is missing.
        ValueError: Its frame data is invalid.
    """  # ruff: ignore[docstring-extraneous-exception] — NumPy propagates file I/O errors.
    orbit = load_orbit(directory)
    model = Image.fromarray(lookup[orbit[0]])
    frames = []
    x, y, lift = pose
    for index in range(PARK_FRAMES):
        travel = max(0, min(1, (index - 2) / 5))
        parked = (
            x + (PARKED[0] - x) * travel,
            y * (1 - travel),
            lift + 3 * min(1, index / 2),
        )
        frames.append(
            scene(
                view,
                bed,
                model,
                project(view, parked),
                1,
                finished=True,
                fade=max(0, (index - 6) / 4),
            ),
        )

    parked_pose = project(view, PARKED)
    for shade in orbit:
        model = Image.fromarray(lookup[shade])
        frames.append(scene(view, bed, model, parked_pose, 1, finished=True, fade=1))

    return frames


def prepare_frames(
    directory: Path,
    position: int,
    file_size: int,
    colour: tuple[int, int, int],
    size: int,
    *,
    finished: bool,
    frame_rate: int,
    previous: Timeline | None = None,
    elapsed: float = 0.0,
    cached: tuple[NDArray[np.uint8], ...] = (),
) -> tuple[tuple[NDArray[np.uint8], ...], Timeline | None]:
    """Prepare a rolling window of the current job or the completed print's orbit.

    Args:
        directory: Confirmed run's immutable local assets.
        position: Last byte position confirmed by OctoPrint.
        file_size: Length of the active G-code in bytes.
        colour: Owner's selected filament highlight colour.
        size: Percentage of the panel to fill.
        finished: Whether this exact run completed successfully.
        frame_rate: Desired frames per second during deposition.
        previous: Prior timing for the same job, if displayed.
        elapsed: Unpaused seconds since the last window was requested.
        cached: Reusable frames at the current size, colour and progress.

    Returns:
        Compositable RGBA frames and a clock for live movement.

    Raises:
        OSError: A run asset is unavailable.
        ValueError: The selected asset is invalid.
    """  # ruff: ignore[docstring-extraneous-exception] — NumPy propagates file I/O errors.
    build = np.load(directory / "build.npy", mmap_mode="r")
    motion = np.load(directory / "motion.npy", mmap_mode="r")
    view = Projection(*map(float, build["view"][0]))
    bed = plate(view)
    lookup = filament_palette(colour)
    if finished:
        frames = finished_frames(
            directory,
            view,
            bed,
            lookup,
            coordinates(motion["xyz"][-1]),
        )
        return tuple(fit(image, size) for image in frames), None

    timeline, retained, path = build_window(
        motion,
        position,
        frame_rate,
        previous,
        elapsed,
        cached,
    )
    if not path:
        return retained, timeline

    offsets, poses = zip(*path, strict=True)
    stages = np.searchsorted(build["offset"], offsets, side="right") - 1
    models = {
        index: Image.fromarray(lookup[build["shade"][index]])
        for index in np.unique(stages)
    }

    @cache
    def draw(index: int, pose: PanelPose) -> NDArray[np.uint8]:
        """Render each distinct view once for this progress interval.

        Args:
            index: Last deposited model stage at this sample.
            pose: Projected carriage and bed positions.

        Returns:
            Panel pixels shared by all samples with the same visible state.
        """
        return fit(scene(view, bed, models[index], pose, position / file_size), size)

    new = tuple(
        draw(int(index), project(view, pose))
        for index, pose in zip(stages, poses, strict=True)
    )
    return retained + new, timeline
