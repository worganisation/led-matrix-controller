"""Full-panel automata driven by displayed frames, including holds and interruptions."""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

import numpy as np
from content.automaton import Automaton

# Settings resolve dataclass annotations at runtime.
from content.base import GridView  # ruff: ignore[typing-only-third-party-import]
from content.dynamic_content import DynamicContent
from utils import const

if TYPE_CHECKING:
    from collections.abc import Generator

CARDINAL = ((-1, 0), (0, 1), (1, 0), (0, -1))


def adjacent(grid: GridView) -> tuple[GridView, ...]:
    """Read each orthogonal neighbour on a wrapping grid.

    Args:
        grid: Two-dimensional cell values.

    Returns:
        Four arrays aligned with the destination cells.
    """
    return tuple(np.roll(grid, offset, axis=(0, 1)) for offset in CARDINAL)


@dataclass(kw_only=True, slots=True, eq=False)
class AmbientAutomaton(Automaton):
    """Run a simulation on demand so alerts pause its complete state."""

    IS_OPAQUE: ClassVar[bool] = True
    RATE: ClassVar[int] = 12

    x_pos: int = 0
    y_pos: int = 0
    _remaining: int = field(init=False, default=0)
    _tick_due: bool = field(init=False, default=False)
    _image: GridView = field(init=False, repr=False)

    __iter__ = DynamicContent.__iter__

    @abstractmethod
    def seed(self) -> None:
        """Set up the initial generation of a new round."""

    def step(self) -> None:
        """Advance one generation using the registered synchronous rules."""
        self._apply_rules(self.pixels, self.frame_index)

    def render(self) -> GridView:
        """Map the current generation to panel colours.

        Returns:
            An RGBA frame at the panel resolution.
        """
        return self.colormap[self.pixels]

    def hold(self, seconds: float) -> None:
        """Extend the current generation's display time.

        Args:
            seconds: Extra time to keep the frame visible.
        """
        self._remaining += const.seconds_to_ticks(seconds)

    def refresh_content(self) -> Generator[None, None, None]:
        """Present the saved frame first on resumption.

        Yields:
            One request for each display tick.
        """
        self._tick_due = False
        yield

        while self.active:
            self._tick_due = True
            yield

    def get_content(self) -> GridView:
        """Consume each requested tick once and cache colours between generations.

        Returns:
            The frame selected for display.
        """
        if self.frame_index < 0 or (self.active and self._tick_due):
            self._tick_due = False
            self.frame_index += 1
            self._remaining -= 1

            if self._remaining <= 0:
                self._remaining = max(1, round(const.TICKS_PER_SECOND / self.RATE))
                if self.frame_index == 0:
                    self.seed()
                else:
                    self.step()

                self._image = self.render()

        return self._image

    def teardown(self) -> None:
        """Start a fresh round when a cancelled simulation is queued again."""
        self.frame_index = -1
        self._remaining = 0
