"""Check the Godzilla vs Kong skyline against isolated frequency bands and silence."""

from __future__ import annotations

import numpy as np
import pytest
from content.audio_motion import AudioMotion
from content.audio_scenes.godzilla_vs_kong import godzilla_vs_kong


@pytest.mark.parametrize(
    ("tower", "hz"),
    list(enumerate((75, 125, 225, 400, 700, 1250, 2100, 3500, 6500, 12000))),
)
def test_windows_follow_frequency(tower: int, hz: int) -> None:
    """Light only the corresponding building at street level.

    Args:
        tower: Expected building from the left.
        hz: Frequency of the active FFT bin.
    """
    motion = AudioMotion()
    audio = np.zeros(883)
    audio[hz // 25] = 1
    motion.advance(audio, 25, 0.01)
    frame = np.asarray(godzilla_vs_kong(motion))

    lit = np.flatnonzero(frame[62, :, 0] > 200)
    assert len(lit) == 4
    assert tower * 64 // 10 <= lit.min() <= lit.max() < (tower + 1) * 64 // 10


def test_windows_hold_one_peak_then_return_to_sleep() -> None:
    """Watch a bass bar fall below its peak, then return to the idle windows."""
    motion = AudioMotion()
    audio = np.zeros(883)
    idle = np.asarray(godzilla_vs_kong(motion))[50:, :6]
    audio[3] = 1
    motion.advance(audio, 25, 0.01)
    full = np.asarray(godzilla_vs_kong(motion))[50:, :6]
    assert full[-2, 1, 1] > full[0, 1, 1]
    assert full[0, 1, 0] > full[-2, 1, 0]

    audio.fill(0)
    motion.advance(audio, 25, 0.14)
    held = np.asarray(godzilla_vs_kong(motion))[50:, :6]
    assert np.count_nonzero(held[0, :, 0] > 200) == 2
    assert np.all(held[3, :, 0] < 200)
    assert np.count_nonzero(held[-2, :, 0] > 200) == 4

    motion.advance(audio, 25, 0.2)
    falling = np.asarray(godzilla_vs_kong(motion))[50:, :6]
    assert np.count_nonzero(falling[6, :, 0] > 200) == 2

    motion.advance(audio, 25, 0.4)
    np.testing.assert_array_equal(np.asarray(godzilla_vs_kong(motion))[50:, :6], idle)
