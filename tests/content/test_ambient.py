"""Check the ambient automata as neighbourhood rules and displayed simulations."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

import numpy as np
import pytest
from content import base
from content.automata import SCENES
from content.automata.ants import DEPARTURE_INTERVAL, NEST, Ant, AntColony, ForagingAnts
from content.automata.coral import RECOVERY, BioluminescentCoral, Polyp
from content.automata.glyphs import MOTIFS, PixelReplicator, ReversibleGas
from content.automata.mycelium import FADE, ROOT, Mycelium, Tissue
from content.automata.territories import CyclicTerritories, Species
from content.base import StopType
from utils import const

if TYPE_CHECKING:
    from content.automata.ambient import AmbientAutomaton
    from content.base import GridView


@pytest.fixture(autouse=True)
def isolate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each experiment its own registry and deterministic random stream.

    Args:
        monkeypatch: Restore process-wide state after the example.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(const, "RNG", np.random.default_rng(8822))


@pytest.mark.parametrize("scene_type", SCENES)
def test_visible_time(scene_type: type[AmbientAutomaton]) -> None:
    """Advance real frames, interrupt mid-tick and resume on the displayed image.

    Args:
        scene_type: Simulation to run through its display iterator.
    """
    scene = scene_type()
    frames = iter(scene)
    next(frames)
    first = scene.get_content().copy()
    assert first.shape == (64, 64, 4)
    assert first.dtype == np.uint8

    for _ in range(2 * const.TICKS_PER_SECOND):
        next(frames)
        if not np.array_equal(first, scene.get_content()):
            break
    else:
        pytest.fail(f"{scene.id} never advanced")

    saved = scene.get_content().copy()
    tick = scene.frame_index
    next(frames)
    scene.stop(StopType.PRIORITY)
    frames.close()

    scene.stop_reason = None
    resumed = iter(scene)
    next(resumed)
    np.testing.assert_array_equal(scene.get_content(), saved)
    assert scene.frame_index == tick
    next(resumed)
    scene.get_content()
    assert scene.frame_index == tick + 1
    scene.stop(StopType.CANCEL)
    resumed.close()
    scene.teardown()

    restarted = iter(scene)
    next(restarted)
    assert scene.get_content().shape == first.shape
    assert scene.frame_index == 0
    restarted.close()


def test_particle_reversal() -> None:
    """Keep every particle and undo each forward configuration in reverse order."""
    gas = ReversibleGas()
    gas.seed()
    for _ in MOTIFS:
        history = [gas.pixels.copy()]
        for _ in range(64):
            gas.step()
            history.append(gas.pixels.copy())

        assert all(board.sum() == history[0].sum() for board in history)
        assert np.count_nonzero(history[0] != history[-1]) > 400

        for previous in reversed(history[:-1]):
            gas.step()
            np.testing.assert_array_equal(gas.pixels, previous)

        gas.step()
        assert gas.generation == 0


def test_replicas_collide_and_reseed() -> None:
    """Four translated copies meet in pairs on opposite sides of a 64-cell torus."""
    art = PixelReplicator()
    art.seed()
    original = art.pixels.copy()

    for generation in range(1, 33):
        art.step()
        if generation in {8, 16}:
            expected = sum(
                np.roll(original, offset, axis=axis)
                for offset in (generation, -generation)
                for axis in (0, 1)
            )
            np.testing.assert_array_equal(art.pixels, expected)

    assert art.pixels.sum() == 0
    art.step()
    assert art.generation == 0
    assert art.pixels.any()
    assert not np.array_equal(original, art.pixels)


def test_territories_vote_simultaneously() -> None:
    """Three turquoise neighbours across the seam win while two leave purple intact."""
    board = CyclicTerritories()
    board.pixels.fill(Species.PURPLE.state)
    board.pixels[-1, :3] = Species.TURQUOISE.state
    board.pixels[-2, :3] = Species.AMBER.state
    board.step()

    assert board.pixels[0, 1] == Species.TURQUOISE.state
    assert board.pixels[-1, 1] == Species.AMBER.state
    assert board.pixels[-2, 1] == Species.PURPLE.state
    assert board.pixels[0, 0] == Species.PURPLE.state


def test_coral_signal_forks_then_recovers() -> None:
    """Carry a flash one hop per generation through a fork before allowing regrowth."""
    reef = BioluminescentCoral()
    reef.pixels[20, 20] = Polyp.FLASH.state
    reef.pixels[20, 21] = Polyp.ALIVE.state
    reef.pixels[19:22, 22] = Polyp.ALIVE.state
    reef.step()
    assert reef.pixels[20, 21] == Polyp.FLASH.state
    assert reef.pixels[20, 22] == Polyp.ALIVE.state

    reef.step()
    assert reef.pixels[20, 20] == Polyp.COOLING.state
    reef.step()
    assert reef.pixels[19, 22] == reef.pixels[21, 22] == Polyp.FLASH.state

    for _ in range(RECOVERY - 1):
        reef.step()

    assert reef.pixels[20, 20] == Polyp.EMPTY.state


def test_colony_traffic_and_feedback() -> None:
    """Keep a single moving scout per dispatch and reinforce successful circuits."""
    colony = AntColony()
    colony.seed()
    rows, cols = colony.lanes
    length = rows.shape[1]
    for tick in range(2 * length):
        expected = np.arange(
            tick % DEPARTURE_INTERVAL,
            min(tick + 1, length),
            DEPARTURE_INTERVAL,
        )
        present = np.nonzero(colony.cells[colony.lanes])[1]
        np.testing.assert_array_equal(np.sort(present), expected)

        if tick == colony.feeder:
            assert np.count_nonzero(colony.cells == Ant.CARRIER.state) == 1

        if tick == length:
            assert colony.scent[rows[:, -1], cols[:, -1]].sum() == 1

        colony.step()

    for winner in range(2):
        colony.scent.fill(0)
        colony.scent[rows[winner, -1], cols[winner, -1]] = 1
        choices = [colony._choose() for _ in range(200)]
        assert 160 < choices.count(winner) < 200


def test_food_outage_and_recovery() -> None:
    """A dry feeder sends empty scouts home until food returns."""
    colony = AntColony()
    colony.seed()
    colony.empty_for[:] = colony.feeder + DEPARTURE_INTERVAL
    for _ in range(colony.feeder):
        colony.step()

    assert Ant.SCOUT.state in colony.cells[colony.lanes][:, colony.feeder]
    for _ in range(DEPARTURE_INTERVAL):
        colony.step()

    assert Ant.CARRIER.state in colony.cells[colony.lanes][:, colony.feeder]


def test_foragers_find_food_and_lay_trails() -> None:
    """A free worker finds a nearby patch and takes a bounded route back home."""
    colony = ForagingAnts()
    colony.seed()
    colony.positions[0] = colony.sites[0] + (2, 0)
    colony.step()
    assert colony.carrying[0]
    source = tuple(colony.positions[0].tolist())

    while colony.carrying[0]:
        distance = np.abs(colony.positions[0] - NEST).max()
        old_positions = colony.positions.copy()
        colony.step()

        assert np.abs(colony.positions[0] - NEST).max() == distance - 1
        assert np.all(np.abs(colony.positions - old_positions) <= 1)
        assert np.all((colony.positions >= 0) & (colony.positions < colony.cells.shape))

    np.testing.assert_array_equal(colony.positions[0], NEST)
    assert 0 < colony.scent[source] < 1


def maze_distances(terrain: GridView) -> dict[tuple[int, int], int]:
    """Measure shortest paths independently with a queue.

    Args:
        terrain: Carved maze before growth begins.

    Returns:
        Minimum number of orthogonal steps to each accessible cell.
    """
    pending = deque([ROOT])
    distances = {ROOT: 0}
    while pending:
        y, x = pending.popleft()
        for cell in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if cell not in distances and terrain[cell] != Tissue.WALL.state:
                distances[cell] = distances[y, x] + 1
                pending.append(cell)

    return distances


def test_mycelium_routes_then_rebuilds() -> None:
    """Validate the complete network against shortest distances across maze cycles."""
    growth = Mycelium()
    growth.seed()
    for _ in range(3):
        original = growth.pixels.copy()
        distance = maze_distances(original)
        longest = max(distance[site] for site in growth.food)
        for _ in range(2 * longest):
            growth.step()

        assert growth.fade == 1
        for site in growth.food:
            cell = site
            for remaining in range(distance[site], 0, -1):
                assert distance[cell] == remaining
                assert growth.pixels[cell] == Tissue.VEIN.state
                parent = divmod(int(growth.parent[cell]), growth.width)
                assert abs(cell[0] - parent[0]) + abs(cell[1] - parent[1]) == 1
                cell = parent

            assert cell == ROOT

        for _ in range(FADE):
            growth.step()

        assert growth.front[ROOT]
        assert not np.array_equal(growth.pixels, original)
