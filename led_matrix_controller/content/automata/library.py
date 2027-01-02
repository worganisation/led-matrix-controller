"""Autonomous full-panel simulations available to the scheduler and emulator."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .ants import AntColony, ForagingAnts
from .coral import BioluminescentCoral
from .glyphs import PixelReplicator, ReversibleGas
from .mycelium import Mycelium
from .territories import CyclicTerritories

if TYPE_CHECKING:
    from .ambient import AmbientAutomaton

SCENES: tuple[type[AmbientAutomaton], ...] = (
    AntColony,
    ForagingAnts,
    ReversibleGas,
    CyclicTerritories,
    BioluminescentCoral,
    PixelReplicator,
    Mycelium,
)
