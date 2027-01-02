"""Two experiments in positive feedback from successful foraging trips."""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING, ClassVar

import numpy as np
from content.base import StateBase
from utils import const

from .ambient import CARDINAL, AmbientAutomaton

if TYPE_CHECKING:
    from content.base import GridView

NEST = (16, 16)
FOOD = (4, 5)
DEPARTURE_INTERVAL = 5
RESTOCK = 180
EXPLORATION = 0.05
SCENT_LIFE = 3 * DEPARTURE_INTERVAL
DIRECTIONS = np.array([
    (-1, 0),
    (-1, 1),
    (0, 1),
    (1, 1),
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, -1),
])
WORKERS = 48
DEPLETION = 0.035


class Ant(StateBase):
    """Visible occupants of one two-pixel square."""

    GROUND = 0, " ", (2, 4, 10, 255)
    SCOUT = 1, "o", (185, 223, 255, 255)
    CARRIER = 2, "*", (255, 181, 25, 255)


class AntScene(AmbientAutomaton):
    """Draw both experiments at two pixels per logical cell."""

    STATE: ClassVar[type[StateBase]] = Ant
    RATE = 18

    def _prepare(self, sites: GridView) -> None:
        """Clear the nest, food timers and pheromone field.

        Args:
            sites: Food locations as row and column pairs.
        """
        self.cells = self.pixels[::2, ::2]
        self.cells.fill(Ant.GROUND.state)
        self.ground = self.colormap[self.cells]
        self.sites = sites
        self.empty_for = np.zeros(len(sites), dtype=np.int_)
        self.scent = np.zeros_like(self.cells, dtype=np.float64)

    def render(self) -> GridView:
        """Draw pheromone trails beneath moving ants, food and the nest.

        Returns:
            An opaque panel frame with dim markers for exhausted sources.
        """
        image = self.colormap[self.cells]
        trail = self.cells == Ant.GROUND.state
        image[trail, :3] = self.ground[trail, :3] + self.scent[trail, None] * (136, 54, 2)
        frame: GridView = image.repeat(2, 0).repeat(2, 1)

        for (row, col), empty in zip(self.sites, self.empty_for, strict=True):
            y, x = 2 * row + 1, 2 * col + 1
            colour = (28, 35, 25) if empty else (75, 217, 70)
            frame[y - 2 : y + 2, x - 3 : x + 3, :3] = colour
            frame[y - 3 : y + 3, x - 2 : x + 2, :3] = colour
            frame[y - 2 : y, x - 2 : x, :3] = (49, 55, 33) if empty else (198, 255, 72)

        y, x = (2 * coord + 1 for coord in NEST)
        frame[y - 2 : y + 2, x - 4 : x + 4, :3] = (153, 79, 226)
        frame[y - 4 : y + 4, x - 2 : x + 2, :3] = (153, 79, 226)
        frame[y - 2 : y + 2, x - 2 : x + 2, :3] = (245, 161, 255)
        return frame


def _lane() -> GridView:
    """Lay out one directed circuit, leaving the shared nest empty.

    Returns:
        The adjacent trail cells in travel order from departure to return.
    """
    bends = (
        NEST,
        (16, 12),
        (12, 12),
        (12, 8),
        (8, 8),
        (8, 11),
        (4, 11),
        FOOD,
        (4, 2),
        (21, 2),
        (21, 6),
        (26, 6),
        (26, 12),
        (22, 12),
        (22, 15),
        (19, 15),
        (19, 16),
        NEST,
    )
    cells: list[GridView] = []
    for start, end in pairwise(bends):
        delta = np.subtract(end, start)
        cells.extend(
            start + distance * np.sign(delta)
            for distance in range(int(np.abs(delta).sum()))
        )

    return np.array(cells[1:])


class AntColony(AntScene):
    """Route scouts on two fixed circuits using only recent successful returns."""

    def seed(self) -> None:
        """Place mirrored trails and send the first scout from the nest."""
        lane = _lane()
        lanes = np.stack((lane, 2 * np.array(NEST) - lane))
        self.lanes = (lanes[:, :, 0], lanes[:, :, 1])
        self.feeder = int(np.flatnonzero((lane == FOOD).all(axis=1))[0])
        self._prepare(lanes[:, self.feeder])
        self.ground[self.lanes] = (10, 24, 43, 255)
        self.departure = 0
        self.step()

    def _choose(self) -> int:
        """Read the two scent markers at the nest and occasionally explore.

        Returns:
            The circuit selected for the next departure.
        """
        rows, cols = self.lanes
        left, right = self.scent[rows[:, -1], cols[:, -1]] > 0.5 / SCENT_LIFE
        if left == right:
            return int(const.RNG.integers(2))

        return int(right) ^ int(const.RNG.random() < EXPLORATION)

    def step(self) -> None:
        """Move one hop simultaneously, collecting food and marking return trails."""
        ants = self.cells[self.lanes]
        self.scent[:] = np.maximum(0, self.scent - 1 / SCENT_LIFE)
        self.scent[self.cells == Ant.CARRIER.state] = 1
        self.empty_for = np.maximum(0, self.empty_for - 1)

        ants[:, 1:] = ants[:, :-1].copy()
        ants[:, 0] = Ant.GROUND.state
        if not self.departure:
            ants[self._choose(), 0] = Ant.SCOUT.state

        self.departure = (self.departure + 1) % DEPARTURE_INTERVAL
        pickup = (ants[:, self.feeder] == Ant.SCOUT.state) & (self.empty_for == 0)
        ants[pickup, self.feeder] = Ant.CARRIER.state
        self.empty_for[pickup & (const.RNG.random(2) < 1 / 32)] = RESTOCK
        self.cells[self.lanes] = ants


class ForagingAnts(AntScene):
    """Combine free-moving workers with a diffusing cellular pheromone field."""

    RATE = 12

    def seed(self) -> None:
        """Launch a group with independent headings and four patches of food."""
        self._prepare(np.array([(4, 9), (7, 27), (27, 23), (22, 4)]))
        self.positions = np.tile(NEST, (WORKERS, 1))
        self.heading = const.RNG.integers(len(DIRECTIONS), size=WORKERS)
        self.carrying = np.zeros(WORKERS, dtype=np.bool_)
        self._food = np.full(self.cells.shape, -1, dtype=np.int_)
        for index, (y, x) in enumerate(self.sites):
            self._food[y - 1 : y + 2, x - 1 : x + 2] = index

        self.step()

    def _explore(self) -> None:
        """Let scouts balance momentum, local scent, visible food and wandering."""
        scouts = ~self.carrying
        candidates = self.positions[scouts, None, :] + DIRECTIONS
        inside = ((candidates >= 0) & (candidates < self.cells.shape)).all(axis=2)
        candidates[~inside] = NEST
        rows, cols = candidates.transpose(2, 0, 1)

        turn = (np.arange(len(DIRECTIONS)) - self.heading[scouts, None]) % len(DIRECTIONS)
        momentum = np.array([0.7, 0.5, 0.1, 0, 0, 0, 0.1, 0.5])
        score = (
            const.RNG.random(turn.shape) + momentum[turn] + 1.25 * self.scent[rows, cols]
        )
        food = self._food[rows, cols]
        score[(food >= 0) & (self.empty_for[food] == 0)] += 3
        score[~inside] = -1

        choice = score.argmax(axis=1)
        self.heading[scouts] = choice
        self.positions[scouts] += DIRECTIONS[choice]

    def _return(self) -> None:
        """Deposit scent and steer loaded workers home along the dominant axis."""
        loaded = self.positions[self.carrying]
        y, x = loaded.T
        self.scent[y, x] = np.minimum(1, self.scent[y, x] + 0.6)
        delta = NEST - loaded
        distance = np.abs(delta)
        stride = const.RNG.random(delta.shape) * distance.max(axis=1, keepdims=True)
        self.positions[self.carrying] += np.sign(delta) * (stride < distance)

        home = self.carrying & (self.positions == NEST).all(axis=1)
        self.carrying[home] = False
        self.heading[home] = const.RNG.integers(len(DIRECTIONS), size=home.sum())

    def step(self) -> None:
        """Diffuse scent, move agents once and project their positions onto the grid."""
        neighbours = sum(np.roll(self.scent, offset, axis=(0, 1)) for offset in CARDINAL)
        self.scent = 0.89 * self.scent + 0.02 * neighbours
        self.empty_for = np.maximum(0, self.empty_for - 1)
        self._explore()
        self._return()

        y, x = self.positions.T
        site = self._food[y, x]
        pickup = ~self.carrying & (site >= 0) & (self.empty_for[site] == 0)
        self.carrying |= pickup
        depleted = site[pickup & (const.RNG.random(WORKERS) < DEPLETION)]
        self.empty_for[depleted] = const.RNG.integers(45, 110, size=len(depleted))

        self.cells.fill(Ant.GROUND.state)
        self.cells[y, x] = Ant.SCOUT.state
        self.cells[y[self.carrying], x[self.carrying]] = Ant.CARRIER.state
