"""Render a grayscale master animation from deposited PrusaSlicer model paths."""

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
from PIL import Image, ImageOps

if TYPE_CHECKING:
    from numpy.typing import NDArray

MOTION_WORD = re.compile(r"([XYZE])\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))")
MODEL_ROLES = {
    "External perimeter",
    "Overhang perimeter",
    "Perimeter",
    "Solid infill",
    "Top solid infill",
    "Bridge infill",
    "Internal bridge infill",
    "Gap fill",
}
SIDE = 192
ELEVATION = math.radians(30)
FRAME_COUNT = 40
FRAME_DURATION_MS = 100


def read_print(gcode: Path) -> NDArray[np.float32]:  # ruff: ignore[complex-structure, too-many-branches, too-many-locals] — G-code modes carry between motion instructions.
    """Read deposited model paths.

    Args:
        gcode: Path to an ASCII PrusaSlicer file using linear moves.

    Returns:
        Rows of start XYZ, end XYZ, bead width and layer height.

    Raises:
        ValueError: The file has no supported model extrusion or contains arc moves.
    """
    roads = array("f")
    position = [0.0, 0.0, 0.0]
    extruder = 0.0
    relative_position, relative_extrusion = False, False
    width, height, role = 0.45, 0.2, ""
    with gcode.open(encoding="utf-8", errors="strict") as source:
        for line in source:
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
            elif opcode in {"G2", "G3"}:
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
                    extruder = new_extruder

                position = endpoint

    if not roads:
        raise ValueError(f"{gcode.name} has no supported model extrusion.")

    return np.asarray(roads).reshape(-1, 8)


def render(gcode: Path, output: Path) -> None:  # ruff: ignore[too-many-locals] — Camera and raster buffers are shared across all angles.
    """Rasterize one rotation and fit all frames to a shared 64-pixel viewport.

    Args:
        gcode: Local PrusaSlicer text G-code.
        output: Destination for the grayscale master GIF.

    Raises:
        ValueError: The print contains unsupported paths or has no visible extrusion.
        OSError: The native rasterizer, input file or output path is unavailable.
    """
    roads = read_print(gcode)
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

    endpoints = np.concatenate((roads[:, :3], roads[:, 3:6]))
    center = (endpoints.min(axis=0) + endpoints.max(axis=0)) / 2
    centered = endpoints - center
    radius = np.linalg.norm(centered[:, :2], axis=1)
    horizontal_extent = 2 * (radius.max() + roads[:, 6].max())
    vertical_extent = (
        2
        * (radius * math.sin(ELEVATION) + abs(centered[:, 2]) * math.cos(ELEVATION)).max()
        + 2 * roads[:, 7].max()
    )

    width = height = SIDE
    scale = 0.87 * min(width / horizontal_extent, height / vertical_extent)
    depth = np.empty((height, width), dtype=np.float32)
    shades = np.empty((height, width), dtype=np.uint8)

    frames = []
    bounds = np.zeros_like(shades)
    for frame_index in range(FRAME_COUNT):
        angle = math.tau * frame_index / FRAME_COUNT + math.radians(28)
        depth.fill(-np.inf)
        shades.fill(0)
        rasterizer.render(
            roads,
            len(roads),
            center,
            angle,
            ELEVATION,
            scale,
            width,
            height,
            depth,
            shades,
        )
        np.maximum(bounds, shades, out=bounds)
        frames.append(Image.fromarray(shades.copy()))

    box = Image.fromarray(bounds).getbbox()
    if box is None:
        raise ValueError("Print has no visible model paths")

    fitted = [
        ImageOps.pad(frame.crop(box), (64, 64), method=Image.Resampling.LANCZOS)
        for frame in frames
    ]
    fitted[0].save(
        output,
        format="GIF",
        save_all=True,
        append_images=fitted[1:],
        duration=FRAME_DURATION_MS,
        loop=0,
        disposal=1,
    )


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
