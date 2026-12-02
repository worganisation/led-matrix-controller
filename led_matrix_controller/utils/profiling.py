"""Profiling utilities for performance analysis."""

from __future__ import annotations

import cProfile
import json
import pstats
import time
from contextlib import contextmanager
from os import getenv
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING
from collections import deque

from wg_utilities.loggers import get_streaming_logger

if TYPE_CHECKING:
    from collections.abc import Iterator

LOGGER = get_streaming_logger(__name__)

PROFILE_ENABLED: bool = True
# Use /tmp for profiling output - this is safe for profiling data
PROFILE_OUTPUT_DIR: Path = Path(
    getenv("PROFILE_OUTPUT_DIR", "/tmp/led_matrix_profiles"),  # noqa: S108
)


class TimingStats:
    """Collect timing statistics for operations."""

    def __init__(self) -> None:
        """Initialize timing statistics."""
        self.timings: dict[str, deque[float]] = {}
        self._lock = Lock()

    def record(self, operation: str, duration: float) -> None:
        """Append a duration to the operation's bounded sample window.

        Args:
            operation: Fixed instrumentation name.
            duration: Elapsed time in seconds.
        """
        with self._lock:
            if operation not in self.timings:
                self.timings[operation] = deque(maxlen=1024)

            self.timings[operation].append(duration)

    def get_stats(self) -> dict[str, dict[str, int | float]]:
        """Summarize the most recent 1,024 samples per operation.

        Returns:
            Counts, durations and percentiles for each bounded sample window.
        """
        with self._lock:
            snapshot = {name: sorted(values) for name, values in self.timings.items()}

        stats: dict[str, dict[str, int | float]] = {}
        for operation, durations in snapshot.items():
            if not durations:
                continue

            count = len(durations)
            total = sum(durations)
            stats[operation] = {
                "count": count,
                "total": total,
                "mean": total / count,
                "min": durations[0],
                "max": durations[-1],
                "p50": durations[count // 2],
                "p95": durations[int(count * 0.95)],
                "p99": durations[int(count * 0.99)],
            }

        return stats

    def save(self, filepath: Path) -> None:
        """Save statistics to a JSON file."""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with filepath.open("w", encoding="utf-8") as f:
            json.dump(self.get_stats(), f, indent=2)


# Global timing stats instance
_timing_stats = TimingStats()

# Global profiler instance - using module-level variable to avoid global statement warnings
_profiler: cProfile.Profile | None = None


@contextmanager
def time_operation(operation: str) -> Iterator[None]:
    """Context manager to time an operation."""
    if not PROFILE_ENABLED:
        yield
        return

    start = time.perf_counter()
    try:
        yield
    finally:
        duration = time.perf_counter() - start
        _timing_stats.record(operation, duration)


def save_profiling_results() -> None:
    """Save profiling results to files."""
    if not PROFILE_ENABLED:
        return

    try:
        PROFILE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        # Save timing statistics (only if we have data)
        if _timing_stats.timings:
            timing_file = PROFILE_OUTPUT_DIR / "timing_stats.json"
            _timing_stats.save(timing_file)
            LOGGER.info("Timing statistics saved to: %s", timing_file)

        # Save cProfile statistics if available
        if _profiler is not None:
            stats_file = PROFILE_OUTPUT_DIR / "cprofile_stats.txt"
            with stats_file.open("w", encoding="utf-8") as f:
                stats = pstats.Stats(_profiler, stream=f)
                stats.sort_stats("cumulative")
                stats.print_stats(50)  # Top 50 functions
            LOGGER.info("cProfile statistics saved to: %s", stats_file)
    except (OSError, PermissionError, ValueError, AttributeError) as err:
        # Don't let profiling save failures crash the service
        LOGGER.warning("Failed to save profiling results: %s", err)


def get_profiler() -> cProfile.Profile | None:
    """Get a cProfile profiler if profiling is enabled."""
    if not PROFILE_ENABLED:
        return None
    # Use module-level variable to store profiler
    # pylint: disable=global-statement
    global _profiler  # noqa: PLW0603
    _profiler = cProfile.Profile()
    return _profiler
