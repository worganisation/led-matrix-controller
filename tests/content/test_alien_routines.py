"""Check the dance rotation with identical lighting and audio on each beat."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from content.audio_motion import AudioMotion
from content.audio_scenes.dancers import dancing_aliens


def test_alien_routines_alternate_with_classic_steps() -> None:
    """Show four distinct routines, returning to the basic steps between them."""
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
            pixels = np.asarray(dancing_aliens(replace(motion, beat=beat), 100))
            green = np.all(pixels == (147, 250, 69), axis=-1)
            pink = np.all(pixels == (255, 131, 222), axis=-1)
            poses.append((green | pink).tobytes())

        return tuple(poses)

    basic = phrase(1)
    assert all(phrase(start) == basic for start in (9, 17, 25, 33))
    assert len({basic, phrase(5), phrase(13), phrase(21), phrase(29)}) == 5
    assert len(set(phrase(21))) == 4
    assert phrase(37) == phrase(5)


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
