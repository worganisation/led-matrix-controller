"""Check the dance rotation with identical lighting and audio on each beat."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from content.audio_motion import AudioMotion
from content.audio_scenes.dancers import dancing_aliens


@pytest.mark.parametrize(("grooviness", "interval"), [(74, 16), (75, 8)])
def test_alien_routines_alternate_with_classic_steps(
    grooviness: int,
    interval: int,
) -> None:
    """Rotate through all the routines with regular steps in between.

    Args:
        grooviness: Slider setting on either side of the frequency change.
        interval: Beats between the starts of consecutive routines.
    """
    motion = AudioMotion(
        elapsed=1.2,
        _last_beat=1,
        flow=1.7,
        lift=0.45,
        kick=0.55,
        bass=0.5,
    )

    def phrase(start: int) -> tuple[bytes, ...]:
        """Capture the dancers' silhouettes at the same point in four kicks.

        Args:
            start: First beat of the phrase.

        Returns:
            One mask of the two dancers' skin colours per beat.
        """
        poses = []
        for beat in range(start, start + 4):
            pixels = np.asarray(dancing_aliens(replace(motion, beat=beat), grooviness))
            green = np.all(pixels == (147, 250, 69), axis=-1)
            pink = np.all(pixels == (255, 131, 222), axis=-1)
            assert green.any()
            assert pink.any()
            poses.append((green | pink).tobytes())

        return tuple(poses)

    basic = phrase(1)
    routine_count = 12
    routines = []
    for cycle in range(routine_count + 1):
        first = cycle * interval + 1
        cue = first + interval - 4
        for start in range(first, cue, 4):
            assert phrase(start) == basic

        routines.append(phrase(cue))

    assert len({basic, *routines[:-1]}) == routine_count + 1
    assert len(set(routines[2])) == 4
    assert routines[-1] == routines[0]


def test_alien_routine_settles_when_the_music_stops() -> None:
    """Keep the midpoint dance and let a high-energy pose relax in silence."""
    motion = AudioMotion(
        beat=5,
        elapsed=1.2,
        _last_beat=1,
        flow=1.7,
        lift=0.45,
        kick=0.55,
        bass=0.5,
    )
    basic = replace(motion, beat=1)
    assert dancing_aliens(motion, 50) == dancing_aliens(basic, 50)
    assert dancing_aliens(motion, 65) == dancing_aliens(basic, 65)
    assert dancing_aliens(replace(motion, beat=13), 65) == dancing_aliens(motion, 100)
    assert dancing_aliens(motion, 100) != dancing_aliens(basic, 100)
    early = replace(motion, elapsed=1.05)
    assert dancing_aliens(early, 100) != dancing_aliens(motion, 100)

    motion.advance(np.zeros(883), 25, 2)
    assert dancing_aliens(motion, 100) == dancing_aliens(replace(motion, beat=1), 100)
