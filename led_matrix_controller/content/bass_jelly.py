"""Render three bioluminescent jellyfish on the 64 by 64 panel."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import ceil, exp, sin, sqrt
from typing import TYPE_CHECKING, Final

import numpy as np
from utils import const

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from .base import GridView

_X = np.arange(const.MATRIX_WIDTH)
_Y = np.arange(const.MATRIX_HEIGHT)[:, None]
_BUBBLES = np.arange(43)
_LARGE: Final = 10
_RIB_THRESHOLD: Final = 0.62
_EDGE_THRESHOLD: Final = 0.42
_REFLECTION_RADIUS: Final = 0.15
_GLEAM_THRESHOLD: Final = 0.91


def _scatter(seed: NDArray[np.int_]) -> NDArray[np.float64]:
    """Distribute bubbles, sand and tendrils consistently between frames.

    Args:
        seed: Indices of the points to scatter.

    Returns:
        Repeatable fractions in the unit interval.
    """
    values: NDArray[np.float64] = np.sin(17.42 + seed * 227.135) * 48358.483
    values -= np.floor(values)
    return values


_WATER = np.zeros((*const.MATRIX_SHAPE, 4), dtype=np.int_)
_WATER[:, :, 3] = 255
_WATER[:, :, :3] = np.linspace((4, 65, 108), (2, 8, 32), 53)[_Y.clip(max=52)]
_SEABED = np.rint(59 + np.sin(_X * 0.15) * 2 + _scatter(_X) * 3)
_WATER[_Y >= _SEABED, :3] = (2, 19, 50)
_DEPTH = _scatter(_BUBBLES + 69) * 65
_SPEED = 1 + 3 * _scatter(_BUBBLES)
_COLUMNS = _scatter(_BUBBLES + 80) * 64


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
class BassJelly:
    """Keep motion continuous across display ticks and priority interruptions."""

    elapsed: float = 0
    flow: float = 0
    bass: float = 0
    kick: float = 0
    lift: float = 0
    mids: float = 0
    treble: float = 0

    def advance(self, audio: NDArray[np.float64], bin_hz: float, dt: float) -> None:
        """Use the bass attack for thrust and sustained energy for expansion.

        Args:
            audio: Normalised FFT magnitudes.
            bin_hz: Frequency spacing in Hz.
            dt: Elapsed playback seconds.
        """
        bass = _level(audio, bin_hz, 40, 180, 0.85)
        onset = max(0.0, bass - self.bass - 0.08)
        self.kick = max(self.kick * exp(-dt / 0.13), min(1.0, 1.6 * onset))
        self.lift += (self.kick - self.lift) * (1 - exp(-dt / 0.09))

        self.bass = _follow(self.bass, bass, dt)
        self.mids = _follow(self.mids, _level(audio, bin_hz, 250, 2500, 1.6), dt)
        self.treble = _follow(self.treble, _level(audio, bin_hz, 4000, 12000, 4), dt)
        self.elapsed += dt
        self.flow += dt * (1 + self.mids)

    def render(self) -> GridView:
        """Draw the surface, rising bubbles and swimmers from back to front.

        Returns:
            One native-resolution RGBA frame.
        """
        t = self.elapsed
        frame = _WATER.copy()
        wave = np.sin(0.32 * _X + t) * 2 + np.sin(0.14 * _X - t * 1.8) * 1.5
        surface = np.maximum(1, np.rint(2 + wave))
        frame[surface > _Y, :3] = (8, 85, 134)
        frame[np.rint(4 + wave).astype(int), _X, :3] = (18, 101, 148)

        y = 63 - (_DEPTH + t * _SPEED) % 65
        x = np.rint(_COLUMNS + 2 * np.sin(_BUBBLES + y * 0.2)).astype(int) % 64
        rows = np.rint(y).astype(int) % 64
        frame[rows, x, :3] = (32, 101, 143)
        glint = sqrt(self.treble) * np.maximum(0, np.cos(6 * t + _BUBBLES[::4])) ** 8
        frame[rows[::4], x[::4], :3] = (107, 202, 231) + glint[:, None] * (148, 53, 24)
        for offset in (-1, 1):
            frame[(rows[::11] + 1) % 64, (x[::11] + offset) % 64, :3] = (55, 155, 191)

        frame[(rows[::11] + 2) % 64, x[::11], :3] = (36, 114, 152)

        _CYAN.draw(
            frame,
            self,
            10 + 2 * sin(t),
            38 + 3 * sin(1.6 * t) + 4 * sin(0.18 * t + 1.8),
        )
        _VIOLET.draw(
            frame,
            self,
            55 + sin(0.7 * t),
            21 + 3 * sin(t) + 5 * sin(0.14 * t + 1.8),
        )
        _PINK.draw(frame, self, 32 + 3 * sin(0.84 * t), 26 + 3 * sin(1.7 * t))

        return frame


class _Jellyfish:
    """Hold the palette and sampled strands of one swimmer."""

    def __init__(
        self,
        size: int,
        phase: float,
        colour: tuple[int, int, int],
        shade: tuple[int, int, int],
        light: tuple[int, int, int],
    ) -> None:
        """Prepare seven strands with different lengths and shaded tips.

        Args:
            size: Resting bell radius in pixels.
            phase: Offset of the swimmer's breathing cycle in radians.
            colour: Main bell colour.
            shade: Shadow colour.
            light: Rim and highlight colour.
        """
        self.size = size
        self.phase = phase
        self.colour = np.array(colour)
        self.shade = np.array(shade)
        self.light = np.array(light)

        self.strands = np.arange(-3, 4)[:, None]
        lengths = np.rint((1.1 + _scatter(self.strands + 3) * 0.85) * size)
        # Subpixel steps keep the curves connected even at the tips.
        self.u = np.linspace(0, 1, size * 6)
        self.depth = self.u * lengths
        base = np.where(self.strands % 2 == 0, self.colour, self.shade)
        self.tails = base[:, None] + (np.array((7, 33, 71)) - base[:, None]) * (
            self.u[:, None] * 0.8
        )
        self.shadows = self.shade + (np.array((6, 29, 72)) - self.shade) * (
            self.u[:, None] * 0.7
        )
        self.highlights = self.light + (self.colour - self.light) * self.u[:, None]

    @lru_cache(maxsize=64)  # ruff: ignore[cached-instance-method] — Only the three fixed swimmers share this cache.
    def _bell(self, wide: int, high: int) -> tuple[GridView, GridView, GridView]:
        """Shade an arched bell with ribs, a reflection and a scalloped rim.

        Args:
            wide: Horizontal radius.
            high: Dome height.

        Returns:
            Row offsets, column offsets and RGB colours of the lit pixels.
        """
        dx, dy = np.meshgrid(np.arange(-wide, wide + 1), np.arange(-high, 4))
        u = dx / wide
        height = np.rint(high * np.sqrt(1 - u**2))
        lip = np.rint(np.cos(4 * np.pi * u + self.phase) * wide * 0.085)
        v = (height + dy) / (high + 0.1)

        shadow = 0.13 + 0.8 * v
        shadow[np.cos(11 * u + 2 * v) > _RIB_THRESHOLD] *= 0.4
        shadow[np.abs(u) * (0.6 - v * 0.25) > _EDGE_THRESHOLD] *= 0.27
        colours = self.colour + (self.shade - self.colour) * shadow[..., None]
        reflection = (u + 0.38) ** 2 + (v - 0.2) ** 2 < _REFLECTION_RADIUS**2
        colours[(dy == -height) | (dy == lip) | reflection] = self.light
        colours[dy == lip + 1] = self.colour

        inside = (dy >= -height) & (dy <= lip + 1)
        return dy[inside], dx[inside], np.rint(colours[inside]).astype(int)

    def _tentacles(
        self,
        rgb: GridView,
        motion: BassJelly,
        x: int,
        y: int,
        wide: int,
    ) -> None:
        """Run travelling waves down the strands, strongest near their tips.

        Args:
            rgb: Panel colour channels.
            motion: Audio envelopes and animation time.
            x: Bell centre column.
            y: Bell rim row.
            wide: Current bell radius.
        """
        u, j, k = self.u, self.depth, self.strands
        t = motion.elapsed
        sway = 0.16 * np.sin(motion.flow * 2.9 - j * 0.38 + k * 0.78)
        sway += 0.32 * np.sin(t * 1.6 - j * 0.16)
        offset = u * self.size * sway * (1 + 0.45 * motion.mids)
        xx = np.rint(x + k * wide * (1 - u * 0.32) / 4 + offset).astype(int)
        yy = np.rint(y + j + np.sin(u * 3 + self.phase + t * 1.5) * 2 * u).astype(int)
        if self.size > _LARGE:
            rgb[yy[1::2], xx[1::2] + 1] = self.shadows

        gleam = np.sin(u * 13 - t * 4 + k) > _GLEAM_THRESHOLD
        rgb[yy, xx] = np.where(gleam[..., None], self.highlights, self.tails)

    def draw(self, frame: GridView, motion: BassJelly, cx: float, cy: float) -> None:
        """Contract the bell, propel it upwards and trail the strands behind it.

        Args:
            frame: RGBA panel being drawn.
            motion: Audio envelopes and animation time.
            cx: Drifting horizontal centre.
            cy: Resting bell rim height.
        """
        t = motion.elapsed
        x, y = round(cx), round(cy - 5 * motion.lift * self.size / _PINK.size)
        pulse = 0.5 + 0.5 * sin(2 * t + self.phase)
        wide = round(
            self.size * (1.07 - 0.095 * pulse + 0.1 * motion.bass - 0.3 * motion.kick),
        )
        high = round(
            self.size * (0.63 + 0.084 * pulse + 0.16 * motion.kick + 0.05 * motion.bass),
        )

        radius = wide * 1.7
        glow = np.maximum(0, 1 - ((_X - x) ** 2 + (_Y - y + 2) ** 2) / radius**2)
        light = (0.22 + 0.26 * motion.bass + 0.1 * motion.kick) * glow**2
        rgb = frame[:, :, :3]
        rgb[:] = rgb + (self.colour - rgb) * light[..., None]

        self._tentacles(rgb, motion, x, y, wide)
        dy, dx, colours = self._bell(wide, high)
        rgb[y + dy, x + dx] = colours
        if self.size > _LARGE:
            rgb[y - 3 + np.array((0, -1, 0, 1, 0)), x + np.arange(-8, 9, 4)] = (
                255,
                205,
                237,
            )


_CYAN = _Jellyfish(6, 1.0, (17, 188, 216), (54, 74, 197), (145, 255, 239))
_VIOLET = _Jellyfish(5, 3.0, (172, 130, 252), (72, 50, 174), (209, 179, 255))
_PINK = _Jellyfish(14, 0.8, (255, 101, 186), (140, 36, 184), (255, 215, 241))
