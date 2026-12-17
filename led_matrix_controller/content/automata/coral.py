"""An excitable reef with slow branching growth and travelling flashes."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import numpy as np
from content.base import StateBase
from utils import const

from .ambient import AmbientAutomaton, adjacent

if TYPE_CHECKING:
    from content.automaton import MaskGen, TargetSlice
    from content.base import GridView

RECOVERY = 55
GROWTH = 0.025
GERMINATION = 0.00002
IGNITION = 0.00004


class Polyp(StateBase):
    """Living, luminous and recovering coral tissue."""

    EMPTY = 0, " ", (0, 1, 7, 255)
    ALIVE = 1, "*", (0, 131, 155, 255)
    FLASH = 2, "!", (222, 255, 247, 255)
    GLOW = 3, "+", (139, 67, 253, 255)
    COOLING = 4, ".", (40, 10, 84, 255)


class BioluminescentCoral(AmbientAutomaton):
    """Propagate light through branches and grow into the space they leave."""

    STATE: ClassVar[type[StateBase]] = Polyp
    RATE = 16

    def seed(self) -> None:
        """Scatter small colonies so the reef can grow from multiple places."""
        self.pixels.fill(Polyp.EMPTY.state)
        self.durations.fill(0)
        sprouts = const.RNG.integers(2, self.height - 2, size=(2, 24))
        y, x = sprouts
        for dy, dx in ((0, 0), (-1, 0), (1, 0), (-1, -1), (-1, 1)):
            self.pixels[y + dy, x + dx] = Polyp.ALIVE.state

    def step(self) -> None:
        """Share neighbour counts across growth, ignition and recovery rules."""
        self.living = self.zeros()
        self.excited = self.fresh_mask()
        for neighbour in adjacent(self.pixels):
            self.living += neighbour == Polyp.ALIVE.state
            self.excited |= neighbour == Polyp.FLASH.state

        previous = self.pixels.copy()
        self.durations += 1
        super().step()
        self.durations[self.pixels != previous] = 0

    def render(self) -> GridView:
        """Fade the violet discharge while the branch recovers.

        Returns:
            The reef with each recovering cell dimmed by age.
        """
        image = self.colormap[self.pixels]
        alive = self.pixels == Polyp.ALIVE.state
        image[alive, 1] = 42 + np.minimum(self.durations[alive], 36) * 4

        cooling = self.pixels == Polyp.COOLING.state
        image[cooling, :3] = (
            (RECOVERY - self.durations[cooling, None])
            * self.colormap[Polyp.COOLING.state, :3]
            // RECOVERY
        )
        return image


@BioluminescentCoral.rule(Polyp.ALIVE, random_multiplier=GROWTH)
def branch(ca: BioluminescentCoral, _: TargetSlice) -> MaskGen:
    """Extend branches without filling gaps between two neighbours.

    Args:
        ca: Reef providing local population counts.
        _: Whole reef.

    Returns:
        A mask generator for empty cells touching one living neighbour.
    """
    return lambda pixels: (pixels == Polyp.EMPTY.state) & (ca.living == 1)


@BioluminescentCoral.rule(Polyp.ALIVE, random_multiplier=GERMINATION)
def germinate(ca: BioluminescentCoral, _: TargetSlice) -> MaskGen:
    """Allow spores to start independent colonies.

    Args:
        ca: Reef providing local population counts.
        _: Whole reef.

    Returns:
        A mask generator for empty cells away from living coral.
    """
    return lambda pixels: (pixels == Polyp.EMPTY.state) & (ca.living == 0)


@BioluminescentCoral.rule(Polyp.FLASH)
def ignite(ca: BioluminescentCoral, _: TargetSlice) -> MaskGen:
    """Start rare discharges and propagate each wave one cell per generation.

    Args:
        ca: Reef containing this generation's excited neighbours.
        _: Whole reef.

    Returns:
        A mask generator for polyps receiving or starting a signal.
    """
    return lambda pixels: (
        (pixels == Polyp.ALIVE.state)
        & (ca.excited | (const.RNG.random(pixels.shape) < IGNITION))
    )


@BioluminescentCoral.rule(Polyp.GLOW)
def afterglow(_ca: BioluminescentCoral, _: TargetSlice) -> MaskGen:
    """Follow the white wave with a violet edge.

    Args:
        _ca: Active reef.
        _: Whole reef.

    Returns:
        A mask generator selecting the previous wavefront.
    """
    return lambda pixels: pixels == Polyp.FLASH.state


@BioluminescentCoral.rule(Polyp.COOLING)
def cool(_ca: BioluminescentCoral, _: TargetSlice) -> MaskGen:
    """Start the refractory period behind the violet edge.

    Args:
        _ca: Active reef.
        _: Whole reef.

    Returns:
        A mask generator selecting the afterglow.
    """
    return lambda pixels: pixels == Polyp.GLOW.state


@BioluminescentCoral.rule(Polyp.EMPTY)
def recover(ca: BioluminescentCoral, _: TargetSlice) -> MaskGen:
    """Free old branches for recolonisation.

    Args:
        ca: Reef tracking recovery in generations.
        _: Whole reef.

    Returns:
        A mask generator selecting fully recovered cells.
    """
    return lambda pixels: (pixels == Polyp.COOLING.state) & (ca.durations >= RECOVERY)
