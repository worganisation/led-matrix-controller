"""Check the London Drive clock tower and oncoming traffic."""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import groupby, pairwise
from operator import itemgetter
from typing import TYPE_CHECKING
from unittest.mock import patch

import numpy as np
from content.audio_motion import AudioMotion
from content.audio_scenes import london
from PIL import Image
from utils.config import SETTINGS

if TYPE_CHECKING:
    import pytest


def test_big_ben_follows_london_time_with_the_music_paused() -> None:
    """Read both hands across half an hour and the switch from GMT to BST."""
    motion = AudioMotion()
    with patch.object(london, "datetime") as clock:
        clock.now.side_effect = datetime(2026, 1, 1, 15, tzinfo=UTC).astimezone
        three = np.asarray(london.london_drive(motion).getchannel("R"))
        clock.now.side_effect = datetime(2026, 1, 1, 15, 30, tzinfo=UTC).astimezone
        half_past = np.asarray(london.london_drive(motion).getchannel("R"))
        clock.now.side_effect = datetime(2026, 7, 1, 15, tzinfo=UTC).astimezone
        four = np.asarray(london.london_drive(motion).getchannel("R"))

    # The long hand points up on the hour and down at half past.
    assert three[11, 18] < three[17, 18]
    assert half_past[17, 18] < half_past[11, 18]
    assert four[11, 18] < four[17, 18]

    # The short hand moves clockwise from three towards four.
    assert three[14, 19] < half_past[14, 19] < four[14, 19]
    assert three[15, 19] > half_past[15, 19] > four[15, 19]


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
