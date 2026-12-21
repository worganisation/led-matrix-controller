"""Simulation scheduling, shutdown and rain clearing regressions."""

from __future__ import annotations

from contextlib import closing
from itertools import islice
from queue import Queue
from threading import Event
from typing import TYPE_CHECKING

import numpy as np
import pytest
from content import base
from content.base import StopType
from content.raining_grid import RainingGrid, State
from utils import const

if TYPE_CHECKING:
    from collections.abc import Generator


@pytest.fixture
def grid(monkeypatch: pytest.MonkeyPatch) -> Generator[RainingGrid, None, None]:
    """Always stop the actual simulation worker."""
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    simulation = RainingGrid(height=16, width=16, rain_chance=0.025)
    yield simulation
    simulation._stop_rules_thread()


def test_large_coprime_frequencies_have_bounded_schedule(grid: RainingGrid) -> None:
    """Legal coprime settings must not materialize their multi-billion-frame LCM."""
    grid.settings["rain_speed"].value = 997
    grid.settings["splash_speed"].value = 991
    grid.setting_update_callback()

    assert len(grid._rule_schedule) == len(grid.rules)
    assert {997, 991} <= {frequency for frequency, _ in grid._rule_schedule}
    frames = iter(grid)
    next(frames)
    frames.close()


def test_scheduler_preserves_rule_cadence(grid: RainingGrid) -> None:
    """A rule runs on frame zero and multiples of its interval, including after resume."""
    mask = np.zeros(grid.shape, dtype=np.bool_)
    mask[0, 0] = True
    grid._rule_schedule = (
        (3, ((slice(None), slice(None)), lambda _: mask, 1, lambda _: True, 1)),
    )
    frames = iter(grid)
    next(frames)
    assert grid.pixels[0, 0] == 1
    frames.close()

    grid.pixels[:] = 0
    frames = iter(grid)
    next(frames)
    assert grid.pixels[0, 0] == 0
    next(frames)
    assert grid.pixels[0, 0] == 0
    next(frames)
    assert grid.pixels[0, 0] == 1
    frames.close()


def test_full_queue_worker_stops(grid: RainingGrid) -> None:
    """A producer with a full queue can stop without a consumer draining it.

    Args:
        grid: Rain simulation with a manually driven worker.
    """
    generated = Event()
    produced = 0

    def generate(_: object) -> np.typing.NDArray[np.bool_]:
        nonlocal produced
        produced += 1
        if produced == 2:
            generated.set()

        return grid.fresh_mask()

    grid.mask_queue = Queue(maxsize=1)
    grid._rule_schedule = (
        (
            1,
            (
                (slice(None), slice(None)),
                generate,
                0,
                lambda _: True,
                1,
            ),
        ),
    )
    grid.active = True
    grid._start_rules_thread()
    assert generated.wait(timeout=1)
    grid._stop_rules_thread()
    assert not grid._rules_thread.is_alive()
    assert grid.mask_queue.empty()


def test_worker_exception_reaches_renderer(grid: RainingGrid) -> None:
    """A broken rule raises at the consumer instead of blocking on an empty queue."""

    def fail(_: object) -> np.typing.NDArray[np.bool_]:
        raise ValueError("broken rule")

    grid._rule_schedule = ((1, ((slice(None), slice(None)), fail, 0, lambda _: True, 1)),)
    frames = iter(grid)
    with pytest.raises(RuntimeError, match="simulation worker") as error:
        next(frames)

    assert isinstance(error.value.__cause__, ValueError)
    assert not grid._rules_thread.is_alive()


def test_switch_clears_buffered_plants_and_keeps_rain_falling(grid: RainingGrid) -> None:
    """Resume at the displayed drop and grow fresh plants only when enabled.

    Args:
        grid: Rain simulation with the real frame producer.
    """
    grid.pixels[-4:, 3] = State.MATURE_PLANT.state
    grid.pixels[-5, 3] = State.GROWABLE_PLANT.state
    grid.pixels[-3, 4] = State.LEAF_1.state
    grid.pixels[1, 7] = State.RAINDROP.state
    grid.plant_count = 1
    grid.plant_growth_chance = 1

    with closing(iter(grid)) as frames:
        next(frames)
        assert grid.pixels[-1, 3] == State.MATURE_PLANT.state
        assert grid.pixels[2, 7] == State.RAINDROP.state

        grid.settings["plants_enabled"].value = False
        next(frames)
        assert grid.pixels[3, 7] == State.RAINDROP.state
        assert (grid.pixels < State.GROWABLE_PLANT.state).all()
        assert grid.plant_count == 0
        assert not grid.durations.any()

    grid.pixels[-2, 8] = State.SPLASHDROP.state
    grid._apply_rules(grid.pixels, grid.splash_speed)
    assert grid.pixels[-1, 8] == State.SPLASHDROP.state

    grid.settings["plants_enabled"].value = True
    grid.pixels[-2, 8] = State.SPLASHDROP.state
    grid.pixels[-1, 8] = State.NULL.state
    grid._apply_rules(grid.pixels, 2 * grid.splash_speed)
    assert grid.pixels[-1, 8] == State.GROWABLE_PLANT.state


def test_remove_wilts_plants_and_drains_rain(grid: RainingGrid) -> None:
    """Clear a full-height plant and falling rain within a second of display ticks.

    Args:
        grid: Simulation with positive rainfall.
    """
    grid.plant_decay_propagation_speed = const.seconds_to_ticks(300)
    grid.pixels[:, 0] = State.MATURE_PLANT.state
    grid.pixels[0, 1] = State.LEAF_1.state
    grid.pixels[-1, -1] = State.GROWABLE_PLANT.state
    grid.pixels[0, 5] = State.RAINDROP.state
    grid.pixels[-1, 6] = State.SPLASHDROP.state
    grid.plant_count = 2
    grid.durations[-1, -1] = 100

    grid.stop(StopType.CANCEL)
    frames = grid.teardown()
    next(frames)
    assert grid.pixels[0, 0] == grid.pixels[0, 1] == State.DYING_PLANT.state
    assert grid.pixels[-1, 0] == State.MATURE_PLANT.state
    assert grid.pixels[1, 5] == State.RAINDROP.state

    tip = [grid.pixels[0, 0] for _ in islice(frames, const.TICKS_PER_SECOND)]
    assert State.DEAD_PLANT.state in tip
    assert len(tip) < const.TICKS_PER_SECOND
    assert not grid.pixels.any()
    assert not grid.durations.any()
    assert grid.plant_count == 0
    assert grid.effective_rain_chance == pytest.approx(0.025)
    assert grid.plant_decay_propagation_speed == const.seconds_to_ticks(300)


@pytest.mark.parametrize("reason", [StopType.EXPIRED, StopType.CANCEL])
def test_weather_clear_uses_normal_decay(
    grid: RainingGrid,
    reason: StopType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Respect the zero rain target while the displayed rain is still fading.

    Args:
        grid: Rain simulation with an isolated young plant.
        reason: Expiry callback or the weather automation's queue removal.
        monkeypatch: Set the pending rain target without starting a transition thread.
    """
    monkeypatch.setattr(grid.settings["rain_chance"], "target_value", 0, raising=False)
    grid.pixels[-1, 5] = State.GROWABLE_PLANT.state
    grid.stop(reason)

    frames = grid.teardown()
    try:
        for _ in range(const.TICKS_PER_SECOND):
            next(frames)

        assert grid.pixels[-1, 5] == State.GROWABLE_PLANT.state
        assert grid.durations[-1, 5] >= const.TICKS_PER_SECOND
    finally:
        frames.close()


def test_interrupted_teardown_preserves_new_settings(grid: RainingGrid) -> None:
    """Clearing uses a transient rain override and preserves a concurrent setting update."""
    grid.pixels[-1, 5] = State.MATURE_PLANT.state
    teardown = grid.teardown()
    next(teardown)
    assert grid.effective_rain_chance == 0

    grid.settings["rain_chance"].value = 0.05
    grid.stop(StopType.PRIORITY)
    with pytest.raises(StopIteration):
        next(teardown)

    assert grid.rain_chance == pytest.approx(0.05)
    assert grid.effective_rain_chance == pytest.approx(0.05)
    assert not grid._rules_thread.is_alive()


def test_closed_teardown_restores_rain(grid: RainingGrid) -> None:
    """Closing a clearing generator also releases its worker and temporary override."""
    original = grid.rain_chance
    teardown = grid.teardown()
    next(teardown)
    teardown.close()
    assert grid.effective_rain_chance == original
    assert not grid._rules_thread.is_alive()


def test_plant_spacing_uses_columns(grid: RainingGrid) -> None:
    """An existing plant excludes nearby columns away from the left edge."""
    grid.plant_growth_chance = 1
    grid.pixels[-1, 8] = State.MATURE_PLANT.state
    grid.pixels[-2, 10] = State.SPLASHDROP.state
    rule = next(rule for rule in grid.rules if rule.rule_func.__name__ == "start_plant")
    assert not rule.mask_generator(grid.pixels).any()

    grid.pixels[-2, 10] = State.NULL.state
    grid.pixels[-2, 2] = State.SPLASHDROP.state
    mask = rule.mask_generator(grid.pixels)
    assert mask.sum() == 1
    assert mask[0, 1]
