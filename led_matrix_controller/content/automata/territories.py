"""A three-species cyclic automaton on a torus."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import numpy as np
from content.base import StateBase
from utils import const

from .ambient import CARDINAL, AmbientAutomaton

if TYPE_CHECKING:
    from content.automaton import MaskGen, TargetSlice

NEIGHBOURS = (*CARDINAL, (-1, -1), (-1, 1), (1, -1), (1, 1))
PATCH = 4
THRESHOLD = 3


class Species(StateBase):
    """Each species consumes the preceding member, wrapping at the end."""

    PURPLE = 0, "P", (51, 13, 91, 255)
    TURQUOISE = 1, "T", (0, 156, 139, 255)
    AMBER = 2, "A", (244, 102, 18, 255)


class CyclicTerritories(AmbientAutomaton):
    """Expand regions where at least three adjacent predators agree."""

    STATE: ClassVar[type[StateBase]] = Species
    RATE = 10

    def seed(self) -> None:
        """Populate the panel with independently coloured four-pixel squares."""
        patches = const.RNG.integers(
            len(Species),
            size=self.pixels[::PATCH, ::PATCH].shape,
        )
        self.pixels[:] = patches.repeat(PATCH, 0).repeat(PATCH, 1)[
            : self.height,
            : self.width,
        ]

    def step(self) -> None:
        """Count predators once for all three transitions and reseed a frozen board."""
        predators = (self.pixels + 1) % len(Species)
        votes = self.zeros()
        for offset in NEIGHBOURS:
            votes += np.roll(self.pixels, offset, axis=(0, 1)) == predators

        self.captured = votes >= THRESHOLD
        if self.captured.any():
            super().step()
        else:
            self.seed()


@CyclicTerritories.rule(Species.TURQUOISE)
def capture_purple(ca: CyclicTerritories, _: TargetSlice) -> MaskGen:
    """Select purple territory claimed by turquoise.

    Args:
        ca: Simulation holding the local vote result.
        _: Entire panel.

    Returns:
        The capture mask generator.
    """
    return lambda pixels: ca.captured & (pixels == Species.PURPLE.state)


@CyclicTerritories.rule(Species.AMBER)
def capture_turquoise(ca: CyclicTerritories, _: TargetSlice) -> MaskGen:
    """Select turquoise territory claimed by amber.

    Args:
        ca: Simulation holding the local vote result.
        _: Entire panel.

    Returns:
        The capture mask generator.
    """
    return lambda pixels: ca.captured & (pixels == Species.TURQUOISE.state)


@CyclicTerritories.rule(Species.PURPLE)
def capture_amber(ca: CyclicTerritories, _: TargetSlice) -> MaskGen:
    """Select amber territory claimed by purple.

    Args:
        ca: Simulation holding the local vote result.
        _: Entire panel.

    Returns:
        The capture mask generator.
    """
    return lambda pixels: ca.captured & (pixels == Species.AMBER.state)
