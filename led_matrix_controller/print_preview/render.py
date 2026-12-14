"""Rasterise byte-indexed build stages and a grounded orbit from one PrusaSlicer job."""

from __future__ import annotations

import ctypes
import math
import re
import sys
from array import array
from itertools import starmap
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
from PIL import Image

if TYPE_CHECKING:
    from numpy.typing import NDArray

MOTION_WORD = re.compile(r"([XYZEF])\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))")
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
AZIMUTH = math.radians(-65)
FRAME_COUNT = 80
FRAME_DURATION_MS = 100


def move_seconds(
    start: list[float],
    end: list[float],
    extrusion: float,
    feed: float,
) -> float:
    """Estimate the duration of a linear move or an extruder-only retraction.

    Args:
        start: Previous XYZ coordinates in millimetres.
        end: Target XYZ coordinates in millimetres.
        extrusion: Signed movement of the extruder drive in millimetres.
        feed: Active G-code feed rate in millimetres per minute.

    Returns:
        Nominal travel time in seconds, or zero before a feed rate is set.
    """
    if feed <= 0:
        return 0.0

    distance = math.dist(start, end) or abs(extrusion)
    return 60 * distance / feed


def read_print(  # ruff: ignore[complex-structure, too-many-locals] — G-code modes carry between motion instructions.
    gcode: Path,
) -> tuple[NDArray[np.float32], NDArray[np.uint64], NDArray[np.float64]]:
    """Read deposited model paths.

    Args:
        gcode: Path to UTF-8 PrusaSlicer G-code using linear moves.

    Returns:
        Segment geometry, end byte offsets and nominal start and end times in seconds.

    Raises:
        OSError: The job file cannot be read.
        ValueError: The file is malformed, contains arc moves or has no supported extrusion.
    """  # ruff: ignore[docstring-extraneous-exception] — Opening the G-code can raise OSError.
    roads = array("f")
    offsets = array("Q")
    times = array("d")
    elapsed = feed = 0.0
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
                new_extruder = (
                    axes["E"] + extruder * relative_extrusion if "E" in axes else extruder
                )
                feed = axes.get("F", feed)
                start = elapsed
                elapsed += move_seconds(position, endpoint, new_extruder - extruder, feed)

                if (
                    role in MODEL_ROLES
                    and new_extruder > extruder
                    and position[:2] != endpoint[:2]
                ):
                    roads.extend((*position, *endpoint, width, height))
                    offsets.append(offset)
                    times.extend((start, elapsed))

                position = endpoint
                extruder = new_extruder

    if not roads:
        raise ValueError(f"{gcode.name} has no supported model extrusion.")

    return (
        np.asarray(roads).reshape(-1, 8),
        np.asarray(offsets, dtype=np.uint64),
        np.asarray(times).reshape(-1, 2),
    )


class Projection(NamedTuple):
    """Orthographic bed origin and projected half-axes in panel pixels."""

    base: float
    xx: float
    xy: float
    yx: float
    yy: float

    def point(self, x: float, y: float, lift: float = 0) -> tuple[int, int]:
        """Project a printer coordinate in the native rasteriser's camera.

        Args:
            x: Carriage position in half-bed widths from centre.
            y: Depth in half-bed lengths from centre.
            lift: Vertical displacement already projected to panel pixels.

        Returns:
            Nearest panel pixel to the projected point.
        """
        return (
            round(31.5 + x * self.xx + y * self.yx),
            round(self.base + x * self.xy + y * self.yy - lift),
        )


class Camera(NamedTuple):
    """Shared framing of the model, moving plate and carriage."""

    center: NDArray[np.float32]
    elevation: float
    scale: float
    radius: float
    floor: float
    view: Projection


def camera(roads: NDArray[np.float32]) -> Camera:
    """Fit the orbit and the full fore-aft travel of the build plate.

    Args:
        roads: Extrusions in print order.

    Returns:
        Native camera parameters and the corresponding projected plate.

    Raises:
        ValueError: The extrusion dimensions or coordinates are invalid.
    """
    if not np.isfinite(roads).all() or np.any(roads[:, 6:] <= 0):
        raise ValueError("Expected finite positions and positive extrusion dimensions")

    endpoints = np.concatenate((roads[:, :3], roads[:, 3:6]))
    center = (endpoints.min(axis=0) + endpoints.max(axis=0)) / 2
    xy = endpoints[:, :2] - center[:2]
    radius = 1.07 * float(np.linalg.norm(xy, axis=1).max() + roads[:, 6].max() / 2)
    floor = float((np.minimum(roads[:, 2], roads[:, 5]) - roads[:, 7]).min())
    height = float(endpoints[:, 2].max()) - floor
    elevation = math.radians(max(21, 39 - 17 * height / radius))

    # The Prusa moves the plate opposite to the Y coordinate of the nozzle.
    travel = radius + float(abs(xy[:, 1]).max())
    right, forward = -math.sin(AZIMUTH), math.cos(AZIMUTH)
    depth = (radius * forward + travel * right) * math.sin(elevation)
    scale = min(
        29 / (radius * right + travel * forward),
        24 / depth,
        43
        / (depth + radius * forward * math.sin(elevation) + height * math.cos(elevation)),
    )
    base = 54 - depth * scale
    center[2] = floor + (base - 31.5) / (scale * math.cos(elevation))
    half = radius * scale
    view = Projection(
        base,
        half * right,
        half * forward * math.sin(elevation),
        half * forward,
        -half * right * math.sin(elevation),
    )

    return Camera(center, elevation, scale, radius, floor, view)


def motion(
    roads: NDArray[np.float32],
    offsets: NDArray[np.uint64],
    times: NDArray[np.float64],
    lens: Camera,
) -> NDArray[np.void]:
    """Index timed extrusion endpoints and the starts of disconnected passes.

    Args:
        roads: Model segments in deposition order.
        offsets: End byte position of each segment.
        times: Nominal start and end times from feed rates and move lengths.
        lens: Camera shared with the native render.

    Returns:
        File offsets, planned seconds, normalised X/Y and projected Z lift.
    """
    # A travel gap ends at the start of the next pass, before its extrusion.
    gaps = np.flatnonzero(times[1:, 0] > times[:-1, 1]) + 1
    poses = np.empty(
        len(roads) + len(gaps),
        dtype=[("offset", "u8"), ("seconds", "f8"), ("xyz", "f4", 3)],
    )
    ends = np.ones(len(poses), dtype=bool)
    starts = gaps + np.arange(len(gaps))
    ends[starts] = False
    poses["offset"][ends] = offsets
    poses["seconds"][ends] = times[:, 1]
    poses["xyz"][ends] = roads[:, 3:6]
    poses["offset"][starts] = offsets[gaps] - 1
    poses["seconds"][starts] = times[gaps, 0]
    poses["xyz"][starts] = roads[gaps, :3]

    poses["xyz"][:, :2] -= lens.center[:2]
    poses["xyz"][:, :2] /= lens.radius
    poses["xyz"][:, 2] -= lens.floor
    poses["xyz"][:, 2] *= lens.scale * math.cos(lens.elevation)

    return poses


def render(gcode: Path, output: Path) -> None:
    """Rasterise the deposition sequence once, then turn the complete model in place.

    Args:
        gcode: Local PrusaSlicer text G-code.
        output: Grayscale Home Assistant GIF, beside the matrix's indexed assets.

    Raises:
        ValueError: The print contains unsupported paths or no visible extrusion.
        OSError: The native rasterizer, input file or output path is unavailable.
    """
    roads, offsets, times = read_print(gcode)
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

    lens = camera(roads)
    np.save(output.with_name("motion.npy"), motion(roads, offsets, times, lens))
    depth = np.full((SIDE, SIDE), -np.inf, dtype=np.float32)
    shades = np.zeros((SIDE, SIDE), dtype=np.uint8)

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
            lens.center,
            azimuth,
            lens.elevation,
            lens.scale * SIDE / 64,
            SIDE,
            SIDE,
            depth,
            shades,
        )

        return Image.fromarray(shades).resize((64, 64), Image.Resampling.LANCZOS)

    # Bound snapshot storage independently of job length. Each road is drawn once
    # during the build, with the same depth buffer carried across checkpoints.
    stops = np.linspace(1, len(roads), min(len(roads), BUILD_STEPS), dtype=int)
    build = np.zeros(
        len(stops) + 1,
        dtype=[
            ("offset", "u8"),
            ("shade", "u1", (64, 64)),
            ("view", "f4", 5),
        ],
    )
    build["view"] = lens.view
    start = 0
    for index, stop in enumerate(stops, 1):
        build["offset"][index] = offsets[stop - 1]
        build["shade"][index] = draw(roads[start:stop], AZIMUTH)
        start = stop

    if not build["shade"][-1].any():
        raise ValueError("Print has no visible model paths")

    np.save(output.with_name("build.npy"), build)
    frames = [Image.fromarray(build["shade"][-1])]
    for index in range(1, FRAME_COUNT):
        depth.fill(-np.inf)
        shades.fill(0)
        frames.append(draw(roads, AZIMUTH + math.tau * index / FRAME_COUNT))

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
