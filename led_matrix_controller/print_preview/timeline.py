"""Sample the current G-code ahead of the panel and synchronise it to OctoPrint."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from print_preview.protocol import ACTIVE_POLL

if TYPE_CHECKING:
    from numpy.typing import NDArray

LOOKAHEAD = 3 * ACTIVE_POLL
MAX_SPEED_CHANGE = 0.05
PARKED = (0.94, 0.0, 5.0)


@dataclass(frozen=True, slots=True)
class Timeline:
    """Map the display clock to the planned G-code time of a rolling window."""

    start: float
    confirmed: float
    speed: float
    frame_rate: int

    @property
    def first(self) -> int:
        """Locate the first sample on the shared timeline.

        Returns:
            Frame number measured from the start of the file.
        """
        return int(self.start * self.frame_rate)

    def cursor(self, elapsed: float) -> float:
        """Advance within the prepared interval, holding at its end.

        Args:
            elapsed: Unpaused seconds since this window was requested.

        Returns:
            Current nominal time in the G-code.
        """
        return self.start + min(LOOKAHEAD, max(0.0, elapsed) * self.speed)

    def aligned_start(
        self,
        previous: Timeline,
        elapsed: float,
        now: float,
        requested: float,
    ) -> float:
        """Continue from the frame the old window reached while rendering.

        Args:
            previous: Clock visible until this window became ready.
            elapsed: Active time on that clock at handover.
            now: Monotonic handover time.
            requested: Monotonic time at which the new window was requested.

        Returns:
            Wall-clock origin that preserves the cursor across a speed change.
        """
        if not self.speed or not previous.speed or self.confirmed < previous.confirmed:
            return requested

        advanced = previous.cursor(elapsed) - self.start
        return now - advanced / self.speed if advanced >= 0 else requested

    def index(self, elapsed: float) -> int:
        """Select a frame without restarting the motion at a report boundary.

        Args:
            elapsed: Unpaused seconds since this window was requested.

        Returns:
            Zero-based frame index in this window.
        """
        return int(self.cursor(elapsed) * self.frame_rate) - self.first


def follow(
    confirmed: float,
    previous: Timeline | None,
    elapsed: float,
    frame_rate: int,
    end: float,
) -> Timeline:
    """Steer the running clock towards a new observation without skipping moves.

    Args:
        confirmed: Planned time at the latest verified file offset.
        previous: Last live window for this run.
        elapsed: Wall time between samples, excluding pauses.
        frame_rate: Requested sampling frequency.
        end: Planned time of the last model extrusion.

    Returns:
        Continuous playback with a bounded correction to the animation speed.
    """
    if previous is None or not previous.speed or confirmed < previous.confirmed:
        return Timeline(confirmed, confirmed, 1.0, frame_rate)

    start = min(end, previous.cursor(elapsed))
    error = confirmed - start
    if error > LOOKAHEAD:
        return Timeline(confirmed, confirmed, 1.0, frame_rate)

    speed = previous.speed
    if elapsed >= 1:
        # A single offset can cover a long straight move. Ease towards the
        # speed that would absorb the drift over the next two reports.
        target = 1 + error / (2 * ACTIVE_POLL)
        change = min(MAX_SPEED_CHANGE, max(-MAX_SPEED_CHANGE, (target - speed) / 4))
        speed = min(1.25, max(0.1, speed + change))

    return Timeline(start, confirmed, speed, frame_rate)


def toolpath(
    motion: NDArray[np.void],
    ticks: NDArray[np.float64],
) -> list[tuple[int, tuple[float, float, float]]]:
    """Sample the timed path, including only deposits reached by each sample.

    Args:
        motion: File offsets, planned seconds and projected nozzle coordinates.
        ticks: Absolute G-code times to display, in seconds.

    Returns:
        Completed file offsets and interpolated poses for the requested samples.
    """
    times = motion["seconds"]
    first = max(0, int(np.searchsorted(times, ticks[0], side="right")) - 1)
    last = int(np.searchsorted(times, ticks[-1], side="right")) + 1
    portion = motion[first:last]
    seconds = portion["seconds"]
    xs, ys, lifts = (np.interp(ticks, seconds, values) for values in portion["xyz"].T)
    reached = np.searchsorted(seconds, ticks, side="right") - 1
    positions = portion["offset"][reached]

    return [
        (int(pos), (float(x), float(y), float(lift)))
        for pos, x, y, lift in zip(positions, xs, ys, lifts, strict=True)
    ]


def coordinates(point: NDArray[np.float32]) -> tuple[float, float, float]:
    """Read one projected nozzle pose from the motion index.

    Args:
        point: Indexed X, Y and lift values.

    Returns:
        Coordinates for drawing the carriage and plate.
    """
    x, y, lift = point
    return float(x), float(y), float(lift)


def build_window(
    motion: NDArray[np.void],
    position: int,
    frame_rate: int,
    previous: Timeline | None,
    elapsed: float,
    cached: tuple[NDArray[np.uint8], ...],
) -> tuple[
    Timeline,
    tuple[NDArray[np.uint8], ...],
    list[tuple[int, tuple[float, float, float]]],
]:
    """Keep overlapping frames and sample only the new end of the lookahead.

    Args:
        motion: Timed path for this run.
        position: Last verified byte offset.
        frame_rate: Requested frames per second.
        previous: Prior timing for the same job, if displayed.
        elapsed: Unpaused elapsed time since the previous report.
        cached: Reusable frames with the same size, palette and progress strip.

    Returns:
        The new clock, retained frames and poses requiring rendering.

    Raises:
        ValueError: The motion data is empty or invalid.
    """
    if not len(motion):
        raise ValueError("Empty motion index")

    index = int(np.searchsorted(motion["offset"], position, side="right")) - 1
    if index < 0:
        return Timeline(0, 0, 0, frame_rate), (), [(position, PARKED)]

    confirmed = float(motion["seconds"][index])
    if not confirmed:
        pose = coordinates(motion["xyz"][index])
        return Timeline(0, 0, 0, frame_rate), (), [(position, pose)]

    end = float(motion["seconds"][-1])
    timeline = follow(confirmed, previous, elapsed, frame_rate, end)
    retained: tuple[NDArray[np.uint8], ...] = ()
    if previous and previous.speed and previous.frame_rate == frame_rate:
        skip = timeline.first - previous.first
        if skip >= 0:
            retained = cached[skip:]

    first = timeline.first + len(retained)
    last = min(
        timeline.first + LOOKAHEAD * frame_rate,
        math.ceil(end * frame_rate),
    )
    if first > last:
        return timeline, retained, []

    ticks = np.arange(first, last + 1, dtype=np.float64) / frame_rate
    np.maximum(ticks, motion["seconds"][0], out=ticks)
    return timeline, retained, toolpath(motion, ticks)
