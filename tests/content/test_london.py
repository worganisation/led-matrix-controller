"""Exercise London Drive's oncoming traffic on the audio travel clock."""

from __future__ import annotations

from itertools import groupby, pairwise
from operator import itemgetter
from typing import TYPE_CHECKING

from content.audio_motion import AudioMotion
from content.audio_scenes import london
from PIL import Image
from utils.config import SETTINGS

if TYPE_CHECKING:
    import pytest


def test_traffic_shuffles_without_repeating_at_the_join(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Follow two runs whose raw permutations meet at the same vehicle.

    Args:
        monkeypatch: Fix the controller seed for repeatable orders and gaps.
    """
    monkeypatch.setattr(SETTINGS, "rng_seed", 1)
    samples = [
        london._passing_vehicle(tick / 20)
        for tick in range(int(2 * london._RUN_LENGTH * 20))
    ]
    passes = [
        (vehicle, [progress for _, progress in group])
        for vehicle, group in groupby(samples, key=itemgetter(0))
    ]

    order = [vehicle for vehicle, _ in passes]
    assert sorted(order[:6]) == sorted(order[6:]) == list(range(6))
    assert order[:6] != order[6:]
    assert len({len(progress) for _, progress in passes}) > 1

    for _, progress in passes:
        assert 0 <= progress[0] < 0.05
        assert 0.95 < progress[-1] < 1
        assert all(a < b for a, b in pairwise(progress))


def test_vehicles_approach_and_pass_in_the_opposite_lane() -> None:
    """Check six distinct arrivals, visible reflections and a clear road at exit."""
    _, times = london._traffic_run(SETTINGS.rng_seed)
    arrivals = set()
    for start, end in pairwise(times):
        near = Image.new("RGB", (64, 64))
        london._traffic(near, AudioMotion(flow=start + 0.6 * (end - start)))
        bounds = near.getbbox()
        assert bounds is not None
        left, top, right, bottom = bounds
        assert 40 < left < right <= 64
        assert top < 40
        assert bottom > 50
        arrivals.add(near.crop((left, top, right, 48)).tobytes())

        gone = Image.new("RGB", (64, 64))
        london._traffic(gone, AudioMotion(flow=start + 0.99 * (end - start)))
        assert gone.getbbox() is None

    assert len(arrivals) == 6
