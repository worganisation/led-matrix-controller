"""Time-based audio envelopes and beat cues for the matrix scenes."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, exp, sqrt
from typing import TYPE_CHECKING, Final

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

_MIN_ATTACK: Final = 0.22
_MIN_BEAT_INTERVAL: Final = 0.18


def _level(
    audio: NDArray[np.float64],
    bin_hz: float,
    low: int,
    high: int,
    gain: float,
) -> float:
    """Measure band energy while rejecting the quiet noise floor.

    Args:
        audio: Normalised positive-frequency FFT bins.
        bin_hz: Frequency spacing of the bins.
        low: Inclusive lower frequency in Hz.
        high: Exclusive upper frequency in Hz.
        gain: Sensitivity relative to the shared peak.

    Returns:
        Strength from zero to one.
    """
    band = audio[ceil(low / bin_hz) : ceil(high / bin_hz)]
    return min(1.0, max(0.0, float(np.linalg.norm(band)) - 0.025) * gain)


def _follow(level: float, target: float, dt: float) -> float:
    """Attack quickly and let the light fade between beats.

    Args:
        level: Previous envelope.
        target: Current band strength.
        dt: Elapsed seconds.

    Returns:
        Smoothed band strength.
    """
    return target + (level - target) * exp(-dt / (0.045 if target > level else 0.24))


@dataclass(slots=True)
class _Band:
    """One equaliser column with a falling bar and a briefly held peak."""

    low: int
    high: int
    gain: float
    level: float = 0
    peak: float = 0
    hold: float = 0

    def advance(self, audio: NDArray[np.float64], bin_hz: float, dt: float) -> None:
        """Catch short transients, then release the bar before the peak marker.

        Args:
            audio: Normalised FFT magnitudes.
            bin_hz: Frequency spacing in Hz.
            dt: Elapsed playback seconds.
        """
        strength = sqrt(_level(audio, bin_hz, self.low, self.high, self.gain))
        self.level = max(strength, self.level * exp(-dt / 0.12))
        if strength >= self.peak:
            self.peak = strength
            self.hold = 0.18
            return

        falling = max(0.0, dt - self.hold)
        self.hold = max(0.0, self.hold - dt)
        self.peak = max(self.level, self.peak - 2.5 * falling)


def _equaliser() -> tuple[_Band, ...]:
    """Space bands roughly by octave and boost the quieter upper harmonics.

    Returns:
        Independent meter state for each column, ordered from bass to treble.
    """
    return (
        _Band(40, 100, 1.0),
        _Band(100, 175, 1.1),
        _Band(175, 300, 1.3),
        _Band(300, 500, 1.5),
        _Band(500, 900, 1.7),
        _Band(900, 1600, 2.0),
        _Band(1600, 2700, 2.5),
        _Band(2700, 4700, 3.0),
        _Band(4700, 8400, 3.5),
        _Band(8400, 16000, 4.0),
    )


@dataclass(slots=True)
class AudioMotion:
    """Keep motion continuous across display ticks and priority interruptions."""

    elapsed: float = 0
    flow: float = 0
    bass: float = 0
    kick: float = 0
    lift: float = 0
    mids: float = 0
    treble: float = 0
    beat: int = 0
    bands: tuple[_Band, ...] = field(default_factory=_equaliser)
    _last_beat: float = -1

    @property
    def beat_age(self) -> float:
        """Measure time since the last detected kick on the playback clock.

        Returns:
            Elapsed seconds, excluding time paused for other content.
        """
        return self.elapsed - self._last_beat

    @property
    def bounce(self) -> float:
        """The delayed push of a bass attack.

        Returns:
            A smooth rise and fall from zero to one.
        """
        return min(1.0, self.lift * 1.9)

    @property
    def swing(self) -> float:
        """Alternating movement on each distinct kick.

        Returns:
            The bounce with a negative or positive direction.
        """
        return self.bounce if self.beat % 2 else -self.bounce

    def advance(self, audio: NDArray[np.float64], bin_hz: float, dt: float) -> None:
        """Track attacks, band levels, held peaks and the midrange-driven clock.

        Args:
            audio: Normalised FFT magnitudes.
            bin_hz: Frequency spacing in Hz.
            dt: Elapsed playback seconds.
        """
        bass = _level(audio, bin_hz, 40, 180, 0.85)
        onset = max(0.0, bass - self.bass - 0.08)
        if onset > _MIN_ATTACK and self.beat_age >= _MIN_BEAT_INTERVAL:
            self.beat += 1
            self._last_beat = self.elapsed

        self.kick = max(self.kick * exp(-dt / 0.13), min(1.0, 1.6 * onset))
        self.lift += (self.kick - self.lift) * (1 - exp(-dt / 0.09))

        self.bass = _follow(self.bass, bass, dt)
        self.mids = _follow(self.mids, _level(audio, bin_hz, 250, 2500, 1.6), dt)
        self.treble = _follow(self.treble, _level(audio, bin_hz, 4000, 12000, 4), dt)
        for band in self.bands:
            band.advance(audio, bin_hz, dt)

        self.elapsed += dt
        self.flow += dt * (1 + self.mids)
