"""Binary particle scattering and parity replication of original pixel motifs."""

from __future__ import annotations

from typing import ClassVar

import numpy as np
from content.base import StateBase

from .ambient import AmbientAutomaton, adjacent

# Each row encodes seven pixels, most significant pixel first.
MOTIFS = (
    (0b1000001, 0b1000001, 0b1000001, 0b1001001, 0b1010101, 0b1100011, 0b1000001),  # W
    (0b0100010, 0b0011100, 0b1001001, 0b0111110, 0b1001001, 0b0111110, 0b1001001),  # ant
    (
        0b0110110,
        0b1111111,
        0b1111111,
        0b0111110,
        0b0011100,
        0b0001000,
        0b0000000,
    ),  # heart
    (
        0b0001000,
        0b0011100,
        0b0111110,
        0b1111111,
        0b0100010,
        0b0101010,
        0b0111010,
    ),  # house
    (0b1000001, 0b1101011, 0b1111111, 0b0111110, 0b0011100, 0b0111010, 0b0100010),  # moth
)
COLOURS = ((8, 215, 196), (255, 165, 32), (249, 40, 91), (107, 95, 245), (94, 210, 50))
HALF_CYCLE = 64


class Ink(StateBase):
    """A binary grid whose lit colour is selected per motif."""

    DARK = 0, " ", (0, 0, 0, 255)
    LIT = 1, "*", (8, 215, 196, 255)


class GlyphAutomaton(AmbientAutomaton):
    """Show each motif for a whole autonomous round."""

    STATE: ClassVar[type[StateBase]] = Ink
    SCALE: ClassVar[int] = 1
    START: ClassVar[int] = 0

    def seed(self) -> None:
        """Open with the simulation's signature motif."""
        self._show(self.START)

    def _show(self, index: int) -> None:
        """Centre a fresh bitmap and pause before its first transition.

        Args:
            index: Position in the repeating motif sequence.
        """
        self.motif = index % len(MOTIFS)
        self.generation = 0
        rows = np.array(MOTIFS[self.motif])[:, None]
        bitmap = (rows >> np.arange(6, -1, -1)) & 1
        stamp = bitmap.repeat(self.SCALE, 0).repeat(self.SCALE, 1)
        y = (self.height - stamp.shape[0]) // 2
        x = (self.width - stamp.shape[1]) // 2

        self.pixels.fill(0)
        self.pixels[y : y + stamp.shape[0], x : x + stamp.shape[1]] = stamp
        self.colormap[Ink.LIT.state, :3] = COLOURS[self.motif]
        self.hold(0.8)


class ReversibleGas(GlyphAutomaton):
    """Scatter particles with self-inverse blocks, then revisit the same tilings."""

    SCALE = 6
    RATE = 18

    def step(self) -> None:
        """Reverse the order of the two partitions at the halfway point."""
        if self.generation == 2 * HALF_CYCLE:
            self._show(self.motif + 1)
            return

        phase = min(self.generation, 2 * HALF_CYCLE - 1 - self.generation) % 2
        shifted = np.roll(self.pixels, (phase, phase), axis=(0, 1))
        blocks = shifted.reshape(self.height // 2, 2, self.width // 2, 2).swapaxes(1, 2)
        odd = blocks.sum(axis=(2, 3)) % 2 == 1
        diagonal = (blocks[:, :, 0, 0] == blocks[:, :, 1, 1]) & (
            blocks[:, :, 1, 0] == blocks[:, :, 0, 1]
        )

        blocks[odd] = blocks[odd, ::-1, ::-1]
        blocks[diagonal] = blocks[diagonal, :, ::-1]
        self.pixels[:] = np.roll(shifted, (-phase, -phase), axis=(0, 1))
        self.generation += 1

        if self.generation == 2 * HALF_CYCLE:
            self.hold(1.2)


class PixelReplicator(GlyphAutomaton):
    """Replicate a motif by XOR of the four wrapping cardinal neighbours."""

    START = 1
    RATE = 9

    def step(self) -> None:
        """Linger on distinct copies and replace an extinguished pattern."""
        if not self.pixels.any():
            self._show(self.motif + 1)
            return

        self.pixels[:] = np.bitwise_xor.reduce(adjacent(self.pixels))
        self.generation += 1

        if self.generation in {8, 16}:
            self.hold(0.65)
        elif not self.pixels.any():
            self.hold(0.15)
