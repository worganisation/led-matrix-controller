"""First-arrival growth and nutrient return signals in a changing labyrinth."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import numpy as np
from content.base import StateBase
from utils import const

from .ambient import CARDINAL, AmbientAutomaton

if TYPE_CHECKING:
    from content.base import GridView

LOOP_CHANCE = 0.12
ROOT = (2, 2)
PITCH = 3
FADE = 24


class Tissue(StateBase):
    """Terrain and persistent growth behind each wavefront."""

    WALL = 0, "#", (0, 0, 4, 255)
    CORRIDOR = 1, " ", (8, 11, 23, 255)
    EXPLORED = 2, ".", (0, 62, 43, 255)
    VEIN = 3, "=", (230, 112, 11, 255)
    TIP = 4, "+", (55, 255, 163, 255)
    PULSE = 5, "*", (255, 255, 190, 255)


class Mycelium(AmbientAutomaton):
    """Discover shortest paths to three nutrient deposits with local parent pointers."""

    STATE: ClassVar[type[StateBase]] = Tissue
    RATE = 25

    def seed(self) -> None:
        """Build a connected maze with loops and start one expanding colony."""
        self.pixels.fill(Tissue.WALL.state)
        self._carve()
        bottom = ROOT[0] + (self.height - 2 * ROOT[0] - 1) // PITCH * PITCH
        right = ROOT[1] + (self.width - 2 * ROOT[1] - 1) // PITCH * PITCH
        self.food = ((ROOT[0], right), (bottom, ROOT[1]), (bottom, right))

        self._sites = self.fresh_mask()
        for site in self.food:
            self._sites[site] = True

        self._indices = np.arange(self.pixels.size).reshape(self.shape)
        self.parent = self._indices.copy()
        self.front = self.fresh_mask()
        self.front[ROOT] = True
        self.pixels[ROOT] = Tissue.EXPLORED.state
        self.pulse = self.fresh_mask()
        self.fade = 0

    def _carve(self) -> None:
        """Connect each junction to the carved region and open occasional loops."""
        self.pixels[ROOT] = Tissue.CORRIDOR.state
        boundary = [ROOT]
        while boundary:
            index = int(const.RNG.integers(len(boundary)))
            y, x = boundary.pop(index)

            for dy, dx in CARDINAL:
                ny, nx = y + dy * PITCH, x + dx * PITCH
                if not (1 < ny < self.height - 2 and 1 < nx < self.width - 2):
                    continue

                if self.pixels[ny, nx] == Tissue.WALL.state:
                    boundary.append((ny, nx))
                elif const.RNG.random() > LOOP_CHANCE:
                    continue

                for distance in range(1, PITCH + 1):
                    self.pixels[y + dy * distance, x + dx * distance] = (
                        Tissue.CORRIDOR.state
                    )

    def _spread(self) -> None:
        """Choose one predecessor per newly reached cell in compass order."""
        fresh = self.fresh_mask()
        for dy, dx in CARDINAL:
            reached = np.roll(self.front, (dy, dx), axis=(0, 1)) & (
                self.pixels == Tissue.CORRIDOR.state
            )
            self.parent[reached] = self._indices[reached] - dy * self.width - dx
            self.pixels[reached] = Tissue.EXPLORED.state
            fresh |= reached

        self.front = fresh

    def step(self) -> None:
        """Spread one hop and send returning pulses along the first-arrival tree."""
        if self.fade:
            if self.fade == FADE:
                self.seed()
                return

            self.fade += 1
            if self.fade == FADE:
                self.hold(1.8)
            return

        self._spread()
        self.pixels[self.pulse] = Tissue.VEIN.state
        returning = self.fresh_mask()
        returning.flat[self.parent[self.pulse]] = True
        if returning[ROOT]:
            self.pixels[ROOT] = Tissue.VEIN.state
            returning[ROOT] = False

        self.pulse = returning | (self.front & self._sites)

        if not self.pulse.any() and np.all(self.pixels[self._sites] == Tissue.VEIN.state):
            self.fade = 1

    def render(self) -> GridView:
        """Highlight live tips, returning signals and routes against the receding maze.

        Returns:
            The glowing network, colony and three food sources.
        """
        image = self.colormap[self.pixels]
        if self.fade:
            background = self.pixels != Tissue.VEIN.state
            image[background, :3] = np.multiply(
                image[background, :3],
                1 - self.fade / FADE,
            )

        image[self.front] = self.colormap[Tissue.TIP.state]
        image[self.pulse] = self.colormap[Tissue.PULSE.state]
        halo = np.maximum.reduce(
            [np.roll(image, offset, axis=(0, 1)) for offset in CARDINAL],
        )
        np.maximum(image, halo // 3, out=image)

        for y, x in self.food:
            image[y - 1 : y + 2, x - 1 : x + 2] = (200, 255, 80, 255)

        y, x = ROOT
        image[y - 1 : y + 2, x - 1 : x + 2] = (174, 110, 255, 255)
        return image
