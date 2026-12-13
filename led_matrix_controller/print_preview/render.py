"""Rasterise byte-indexed build stages and a grounded orbit from one PrusaSlicer job."""

from __future__ import annotations

import ctypes
import math
import re
import sys
from array import array
from itertools import starmap
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

if TYPE_CHECKING:
    from numpy.typing import NDArray

MOTION_WORD = re.compile(r"([XYZE])\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))")
MODEL_ROLES = {
    "External perimeter",
    "Overhang perimeter",
    "Perimeter",
    "Internal infill",
    "Solid infill",
    "Top solid infill",
    "Bridge infill",
    "Internal bridge infill",
    "Gap fill",
}
SIDE = 256
BUILD_STEPS = 1024
FRAME_COUNT = 80
FRAME_DURATION_MS = 100


def read_print(gcode: Path) -> tuple[NDArray[np.float32], NDArray[np.uint64]]:  # ruff: ignore[complex-structure, too-many-branches, too-many-locals] — G-code modes carry between motion instructions.
    """Read deposited model paths.

    Args:
        gcode: Path to UTF-8 PrusaSlicer G-code using linear moves.

    Returns:
        Rows of start XYZ, end XYZ, bead width and layer height, and their end byte offsets.

    Raises:
        OSError: The job file cannot be read.
        ValueError: The file is malformed, contains arc moves or has no supported extrusion.
    """  # ruff: ignore[docstring-extraneous-exception] — Opening the G-code can raise OSError.
    roads = array("f")
    offsets = array("Q")
    offset = 0
    position = [0.0, 0.0, 0.0]
    extruder = 0.0
    relative_position, relative_extrusion = False, False
    width, height, role = 0.45, 0.2, ""
    with gcode.open("rb") as source:
        for raw in source:
            offset += len(raw)
            line = raw.decode("utf-8")
            command, _, comment = line.partition(";")
            comment = comment.strip()
            if comment.startswith("TYPE:"):
                role = comment[5:].strip()
            elif comment.startswith("HEIGHT:"):
                height = float(comment[7:])
            elif comment.startswith("WIDTH:"):
                width = float(comment[6:])

            words = command.strip().split(maxsplit=1)
            if not words:
                continue

            opcode = words[0]
            if opcode in {"G90", "G91"}:
                relative_position = relative_extrusion = opcode == "G91"
            elif opcode in {"M82", "M83"}:
                relative_extrusion = opcode == "M83"
            elif opcode in {"G2", "G3", "G02", "G03"}:
                raise ValueError(
                    f"{gcode.name} uses arc moves. Linear G-code is required.",
                )
            elif opcode in {"G0", "G1", "G92"} and len(words) > 1:
                axes = {
                    axis: float(value) for axis, value in MOTION_WORD.findall(words[1])
                }
                if opcode == "G92":
                    position = list(starmap(axes.get, zip("XYZ", position, strict=True)))
                    extruder = axes.get("E", extruder)
                    continue

                endpoint = [
                    axes[axis] + old * relative_position if axis in axes else old
                    for axis, old in zip("XYZ", position, strict=True)
                ]
                if "E" in axes:
                    new_extruder = axes["E"] + extruder * relative_extrusion
                    if (
                        role in MODEL_ROLES
                        and new_extruder > extruder
                        and position[:2] != endpoint[:2]
                    ):
                        roads.extend((*position, *endpoint, width, height))
                        offsets.append(offset)
                    extruder = new_extruder

                position = endpoint

    if not roads:
        raise ValueError(f"{gcode.name} has no supported model extrusion.")

    return np.asarray(roads).reshape(-1, 8), np.asarray(offsets, dtype=np.uint64)


def camera(
    roads: NDArray[np.float32],
) -> tuple[NDArray[np.float32], float, float]:
    """Fit every angle to the bed with a common axis and room for the carriage.

    Args:
        roads: Extrusions in print order.

    Returns:
        World-space camera centre, elevation in radians and pixels per millimetre.

    Raises:
        ValueError: The extrusion dimensions or coordinates are invalid.
    """
    if not np.isfinite(roads).all() or np.any(roads[:, 6:] <= 0):
        raise ValueError("Expected finite positions and positive extrusion dimensions")

    endpoints = np.concatenate((roads[:, :3], roads[:, 3:6]))
    center = (endpoints.min(axis=0) + endpoints.max(axis=0)) / 2
    radius = float(
        np.linalg.norm(endpoints[:, :2] - center[:2], axis=1).max()
        + roads[:, 6].max() / 2,
    )
    floor = float((np.minimum(roads[:, 2], roads[:, 5]) - roads[:, 7]).min())
    height = float(endpoints[:, 2].max()) - floor

    # Look down further on flat parts. Keep the front of the footprint at row 53.
    elevation = math.radians(max(23, 49 - 35 * height / (2 * radius)))
    depth = 2 * radius * math.sin(elevation)
    scale = min(52 / (2 * radius), 43 / (depth + height * math.cos(elevation)))
    center[2] = floor + (21 / scale - depth / 2) / math.cos(elevation)

    return center, elevation, scale * SIDE / 64


def render(gcode: Path, output: Path) -> None:
    """Rasterise the deposition sequence once, then turn the complete model in place.

    Args:
        gcode: Local PrusaSlicer text G-code.
        output: Grayscale Home Assistant GIF, beside the matrix's indexed assets.

    Raises:
        ValueError: The print contains unsupported paths or no visible extrusion.
        OSError: The native rasterizer, input file or output path is unavailable.
    """
    roads, offsets = read_print(gcode)
    try:
        rasterizer = ctypes.CDLL(str(Path(__file__).with_name("raster.so")))
    except OSError as exc:
        raise OSError(
            "Cannot load raster.so; build it with make install-preview",
        ) from exc

    floats = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
    rasterizer.render.argtypes = (
        floats,
        ctypes.c_size_t,
        floats,
        ctypes.c_float,
        ctypes.c_float,
        ctypes.c_float,
        ctypes.c_int,
        ctypes.c_int,
        floats,
        np.ctypeslib.ndpointer(dtype=np.uint8, flags="C_CONTIGUOUS"),
    )
    rasterizer.render.restype = None

    center, elevation, scale = camera(roads)
    depth = np.full((SIDE, SIDE), -np.inf, dtype=np.float32)
    shades = np.zeros((SIDE, SIDE), dtype=np.uint8)
    angle = math.radians(-55)

    def draw(segments: NDArray[np.float32], azimuth: float) -> Image.Image:
        """Accumulate extrusions into the depth buffer and sample the panel.

        Args:
            segments: Newly deposited roads for this view.
            azimuth: Horizontal camera angle in radians.

        Returns:
            A shaded 64-pixel square with black outside the model.
        """
        rasterizer.render(
            segments,
            len(segments),
            center,
            azimuth,
            elevation,
            scale,
            SIDE,
            SIDE,
            depth,
            shades,
        )

        return Image.fromarray(shades).resize((64, 64), Image.Resampling.LANCZOS)

    # Bound runtime storage independently of job length. Each road is drawn once
    # during the build, with the same depth buffer carried across checkpoints.
    stops = np.linspace(1, len(roads), min(len(roads), BUILD_STEPS), dtype=int)
    build = np.zeros(
        len(stops) + 1,
        dtype=[
            ("offset", "u8"),
            ("shade", "u1", (64, 64)),
            ("back", "u1"),
        ],
    )
    build["back"] = round(54 - 57 * math.sin(elevation))
    start = 0
    for index, stop in enumerate(stops, 1):
        build["offset"][index] = offsets[stop - 1]
        build["shade"][index] = draw(roads[start:stop], angle)
        start = stop

    if not build["shade"][-1].any():
        raise ValueError("Print has no visible model paths")

    np.save(output.with_name("build.npy"), build)
    frames = [Image.fromarray(build["shade"][-1])]
    for index in range(1, FRAME_COUNT):
        depth.fill(-np.inf)
        shades.fill(0)
        frames.append(draw(roads, angle + math.tau * index / FRAME_COUNT))

    np.save(
        output.with_name("turn.npy"),
        np.stack([np.asarray(frame) for frame in frames]),
    )
    frames[0].save(
        output,
        format="GIF",
        save_all=True,
        append_images=frames[2::2],
        duration=FRAME_DURATION_MS,
        loop=0,
        disposal=1,
    )


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
