"""Exercise the autonomous Snake rules and priority interruptions."""

from __future__ import annotations

from itertools import islice
from pathlib import Path
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock, patch

import numpy as np
import pytest
from content import GifViewer, RainingGrid, Snake, base
from content.base import StopType
from content.raining_grid import State as RainState
from content.snake import (
    COLUMNS,
    INITIAL_LENGTH,
    RESTART_TICKS,
    ROWS,
    START,
    TOPIC,
    ScoreScope,
    State,
)
from models.matrix import Matrix
from utils import const
from utils.mqtt_discovery import register_discovery

if TYPE_CHECKING:
    from collections.abc import Iterator

    from content.base import GridView
    from content.snake import Cell
    from utils.mqtt import MqttClient


@pytest.fixture
def game(monkeypatch: pytest.MonkeyPatch) -> Snake:
    """Isolate the registry and make food placement repeatable.

    Args:
        monkeypatch: Restore shared state after each test.

    Returns:
        An autonomous round with one tick per move.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(const, "RNG", np.random.default_rng(8822))
    return Snake(snake_speed=1)


def displayed_frames(game: Snake) -> Iterator[GridView]:
    """Read the board for each frame selected for display.

    Args:
        game: Round being simulated.

    Yields:
        The pixels sent to the matrix on each tick.
    """
    for _ in game:
        yield game.get_content()


def place_snake(game: Snake, cells: list[Cell], food: Cell) -> None:
    """Set up a connected trail with the head first and the oldest cell last.

    Args:
        game: Running automaton.
        cells: Positions in trail order.
        food: Position of the only apple.
    """
    game.pixels.fill(State.EMPTY.state)
    game.durations.fill(0)
    game.head_location = cells[0]
    game.direction = cells[0][0] - cells[1][0], cells[0][1] - cells[1][1]
    game.snake_length = len(cells)
    for age, cell in enumerate(cells):
        game.pixels[cell] = State.BODY.state if age else State.HEAD.state
        game.durations[cell] = age

    game.pixels[food] = State.FOOD.state
    game.food_count = 1


def test_independent_automata(game: Snake) -> None:
    """Rain and Snake interpret overlapping cell numbers within their own rules.

    Args:
        game: Isolated Snake automaton.
    """
    rain = RainingGrid()
    assert State.by_value(1) is State.HEAD
    assert RainState.by_value(1) is RainState.RAINDROP
    assert all(isinstance(rule.to_state, State) for rule in game.rules)
    assert rain.rules
    assert all(isinstance(rule.to_state, RainState | tuple) for rule in rain.rules)


def test_autonomous_food_growth_and_sensors(game: Snake, mqtt_client: MqttClient) -> None:
    """Start moving immediately, consume an apple, turn towards the next and grow.

    Args:
        game: Isolated Snake automaton.
        mqtt_client: Disconnected controller client.
    """
    register_discovery(mqtt_client, (game,))
    client = cast("Mock", mqtt_client)
    frames = displayed_frames(game)
    assert next(frames).shape == (64, 64, 4)

    list(islice(frames, 3))
    assert game.head_location == (6, 10)
    assert game.snake_length == 4
    assert game.high_score == 1
    assert np.count_nonzero(game.pixels == State.FOOD.state) == game.food_count == 1
    assert sorted(game.durations[game.pixels == State.BODY.state]) == [1, 2, 3]
    client.publish.assert_any_call(
        f"{TOPIC}/parameter/snake-length",
        4,
        qos=1,
        retain=True,
    )
    client.publish.assert_any_call(f"{TOPIC}/parameter/food-count", 1, qos=1, retain=True)
    client.publish.assert_any_call(f"{TOPIC}/parameter/high-score", 1, qos=1, retain=True)

    list(islice(frames, 3))
    assert game.head_location == (3, 10)
    assert game.snake_length == 5
    assert game.high_score == 2

    game.stop(StopType.CANCEL)
    game.teardown()
    client.publish.assert_any_call(f"{TOPIC}/parameter/food-count", 0, qos=1, retain=True)


def test_boolean_intervals_keep_last_valid_rates(game: Snake) -> None:
    """Keep moving and spawning fruit on schedule after malformed MQTT messages.

    Args:
        game: Isolated Snake automaton.
    """
    frames = displayed_frames(game)
    next(frames)

    for slug, ticks in (("snake_speed", 2), ("food_generation_freq", 3)):
        setting = game.settings[slug]
        setting.matrix = Mock(spec=Matrix)
        setting.on_message(ticks)
        setting.on_message(raw_payload=False)

    next(frames)
    assert (game.head_location, game.food_count) == (START, 1)
    next(frames)
    assert (game.head_location, game.food_count) == ((6, 8), 1)
    next(frames)
    assert (game.head_location, game.food_count) == ((6, 8), 2)


def test_turn_chance_respects_cooldown(game: Snake) -> None:
    """Wait the default number of visible ticks before a discretionary turn.

    Args:
        game: Isolated Snake automaton.
    """
    game.snake_speed = 10
    game.settings["turn_chance"].value = 100
    frames = displayed_frames(game)
    next(frames)
    list(islice(frames, 10))
    assert game.head_location == (6, 8)

    list(islice(frames, 10))
    assert game.head_location in {(5, 8), (7, 8)}


def test_escape_along_departing_tail(game: Snake) -> None:
    """Escape from a corner through a tail that moves on this same tick.

    Args:
        game: Isolated Snake automaton.
    """
    frames = displayed_frames(game)
    next(frames)
    place_snake(game, [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 3))
    next(frames)

    assert game.head_location == (0, 1)
    assert game.pixels[0, 1] == State.HEAD.state
    assert game.durations[0, 1] == 0
    assert np.count_nonzero(game.pixels == State.BODY.state) == 3


def test_trapped_round_restarts_after_visible_delay(game: Snake) -> None:
    """Hold the last valid board across an alert and start the next round unaided.

    Args:
        game: Isolated Snake automaton.
    """
    frames = displayed_frames(game)
    next(frames)
    place_snake(game, [(0, 0), (1, 0), (1, 1), (0, 1), (0, 2)], (0, 3))
    final = next(frames)
    assert (game.status, game.head_location) == ("lost", (0, 0))

    list(islice(frames, RESTART_TICKS - 1))
    game.stop(StopType.PRIORITY, reset_priority=False)
    game.stop_reason = None
    resumed = displayed_frames(game)
    np.testing.assert_array_equal(next(resumed), final)
    next(resumed)
    assert game.status == "playing"
    assert game.snake_length == INITIAL_LENGTH
    assert game.head_location == START
    next(resumed)
    assert game.head_location == (6, 8)


def test_last_free_cell_wins(game: Snake) -> None:
    """Eating the last free cell wins and preserves the record across rounds.

    Args:
        game: Isolated Snake automaton.
    """
    frames = displayed_frames(game)
    next(frames)
    trail = [
        (y, x if y % 2 == 0 else COLUMNS - 1 - x)
        for y in range(ROWS)
        for x in range(COLUMNS)
    ]
    place_snake(game, trail[1:], trail[0])
    next(frames)
    assert game.status == "won"
    assert game.snake_length == game.pixels.size
    assert game.food_count == 0

    list(islice(frames, RESTART_TICKS))
    assert game.snake_length == INITIAL_LENGTH
    assert game.high_score == game.pixels.size - INITIAL_LENGTH


def test_interrupt_between_frame_selection_and_display(game: Snake) -> None:
    """Keep the last visible board if an alert takes the pending growth frame.

    Args:
        game: Isolated Snake automaton.
    """
    frames = iter(game)
    for _ in range(3):
        next(frames)
        game.get_content()

    visible = game.pixels.copy()
    next(frames)
    game.stop(StopType.PRIORITY, reset_priority=False)
    frames.close()

    game.stop_reason = None
    resumed = displayed_frames(game)
    next(resumed)
    np.testing.assert_array_equal(game.pixels, visible)
    assert game.head_location == (6, 9)

    next(resumed)
    assert game.head_location == (6, 10)
    assert game.high_score == 1


def test_alerts_restore_game_and_both_countdowns(
    game: Snake,
    mqtt_client: MqttClient,
) -> None:
    """Play back-to-back alerts halfway through a move, then resume autonomously.

    Args:
        game: Isolated Snake automaton.
        mqtt_client: Disconnected controller client.
    """
    game.snake_speed = 4
    game.food_generation_freq = 15
    bell = GifViewer(path=Path("alert/bell.gif"), frame_multiplier=10)
    door = GifViewer(path=Path("door/animated.gif"), frame_multiplier=2)
    driver = Mock(width=64, height=64)
    with patch("models.matrix.mtrx.RGBMatrix", return_value=driver):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={Snake: set()})

    matrix.register_content(game, bell, door)
    boards = []
    alerts = []

    def display(canvas: object) -> object:
        """Inject priority requests at real scheduler frame boundaries.

        Args:
            canvas: Frame being presented by the driver.

        Returns:
            The next drawing canvas.
        """
        if matrix.current_content is game:
            boards.append((
                matrix.array.copy(),
                game.pixels.copy(),
                game.durations.copy(),
                game.frame_index,
            ))
            if len(boards) == 15:
                matrix.request_content({"id": bell.id, "priority": 1})
                matrix.request_content({"id": door.id, "priority": 2})
            elif len(boards) == 18:
                matrix.request_content({"id": game.id, "priority": None})
        elif matrix.current_content is not None:
            alerts.append(matrix.current_content.id)
            assert game.stop_reason is StopType.PRIORITY
            assert game.frame_index == 14
            assert game.high_score == 1

        return canvas

    driver.SwapOnVSync.side_effect = display
    with patch.object(matrix, "_start_content_thread"):
        matrix.request_content({"id": game.id, "priority": 3})
        matrix._run_content_loop()

    assert alerts == [bell.id] * bell.canvas_count + [door.id] * door.canvas_count
    before, restored, spawned, moved = boards[-4:]
    np.testing.assert_array_equal(before[0], restored[0])
    np.testing.assert_array_equal(before[1], restored[1])
    np.testing.assert_array_equal(before[2], restored[2])
    assert before[3] == restored[3] == 14

    assert spawned[3] == 15
    assert np.count_nonzero(spawned[1] == State.FOOD.state) == 2
    assert moved[3] == 16
    assert moved[1][5, 10] == State.HEAD.state
    assert game.stop_reason is StopType.CANCEL
    assert matrix.current_content is None


@pytest.mark.parametrize("timing", ["before_bell", "during_bell", "same_frame"])
def test_cancel_with_bell_starts_a_fresh_round(
    game: Snake,
    mqtt_client: MqttClient,
    timing: str,
) -> None:
    """Withdraw the request before or during an alert and reselect Snake.

    Args:
        game: Isolated Snake automaton.
        mqtt_client: Disconnected controller client.
        timing: When cancellation and reselection arrive relative to the bell.
    """
    bell = GifViewer(path=Path("alert/bell.gif"))
    driver = Mock(width=64, height=64)
    with patch("models.matrix.mtrx.RGBMatrix", return_value=driver):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    matrix.register_content(game, bell)
    register_discovery(mqtt_client, (game,))
    positions = []
    bell_started = False

    def display(canvas: object) -> object:
        """Cancel and reselect the simulation around the bell request.

        Args:
            canvas: Frame presented by the driver.

        Returns:
            The next drawing canvas.
        """
        nonlocal bell_started

        if matrix.current_content is game:
            positions.append(game.head_location)
            if len(positions) == 4:
                if timing != "during_bell":
                    matrix.request_content({"id": game.id, "priority": None})

                matrix.request_content({"id": bell.id, "priority": 1})
                if timing == "same_frame":
                    matrix.request_content({"id": game.id, "priority": 3})

            elif len(positions) == 5:
                matrix.request_content({"id": game.id, "priority": None})
        elif matrix.current_content is bell and not bell_started:
            bell_started = True
            if timing == "during_bell":
                matrix.request_content({"id": game.id, "priority": None})

            assert (game.snake_length, game.food_count) == (0, 0)
            cast("Mock", mqtt_client).publish.assert_any_call(
                f"{TOPIC}/parameter/snake-length",
                0,
                qos=1,
                retain=True,
            )
            if timing != "same_frame":
                matrix.request_content({"id": game.id, "priority": 3})

        return canvas

    driver.SwapOnVSync.side_effect = display
    with patch.object(matrix, "_start_content_thread"):
        matrix.request_content({"id": game.id, "priority": 3})
        matrix._run_content_loop()

    assert bell_started
    assert positions == [START, (6, 8), (6, 9), (6, 10), START]
    assert game.session_best == 0
    assert game.all_time_best == 1


@pytest.mark.parametrize("width", range(2, 7))
def test_width_changes_on_display_frame(game: Snake, width: int) -> None:
    """Resize the playfield and follow the first apple with working CA masks.

    Args:
        game: Isolated game with one tick per move.
        width: Selected size of each body segment.
    """
    frames = displayed_frames(game)
    next(frames)
    game.settings["width_pixels"].matrix = Mock()
    game.settings["width_pixels"].on_message(width)
    game.settings["width_pixels"].on_message(raw_payload=True)
    next(frames)
    assert game.shape == (52 // width, 60 // width)
    assert game.durations.shape == game.pixels.shape

    image = next(islice(frames, 2 - game.frame_index, None))

    assert game.snake_length == 4
    assert np.count_nonzero(game.pixels == State.BODY.state) == 3
    assert np.count_nonzero(np.all(image == State.HEAD.color, axis=-1)) == width**2 - 2


def test_intelligence_controls_planning(game: Snake) -> None:
    """Choose between food routing and wandering without reversing.

    Args:
        game: Isolated game with a seeded random generator.
    """
    game._reset()
    game.turn_chance = 0
    game.intelligence = 99
    assert game._next_head() == (6, 8)
    game.intelligence = 0
    assert {game._next_head() for _ in range(40)} == {(6, 8), (5, 7), (7, 7)}


def test_record_scope_during_session(game: Snake, mqtt_client: MqttClient) -> None:
    """Keep the saved best across cancellation and update the crown immediately.

    Args:
        game: Isolated game with one tick per move.
        mqtt_client: Broker double that records retained writes.
    """
    register_discovery(mqtt_client, (game,))
    frames = displayed_frames(game)
    list(islice(frames, 4))
    cast("Mock", mqtt_client).publish.assert_any_call(
        f"{TOPIC}/parameter/all-time-best",
        1,
        qos=1,
        retain=True,
    )
    game.restore_record(73)
    writes = cast("Mock", mqtt_client).publish.call_args_list
    topic = f"{TOPIC}/parameter/all-time-best"
    assert [call.args[1] for call in writes if call.args[0] == topic] == [1, 73]

    game.restore_record(2)
    game.restore_record(73)
    assert [call.args[1] for call in writes if call.args[0] == topic] == [1, 73, 73]

    game.snake_speed = 100
    session = next(frames)
    game.score_scope = ScoreScope.ALL_TIME
    record = next(frames)
    assert game.high_score == 73
    assert np.any(session[:8, 51:] != record[:8, 51:])
    np.testing.assert_array_equal(session[8:], record[8:])
    game.teardown()
    assert game.high_score == 73
    game.score_scope = ScoreScope.SESSION
    assert game.high_score == 0


def test_game_over_replaces_entire_playfield(game: Snake) -> None:
    """Hold a clean result without carrying pixels between different trails.

    Args:
        game: Isolated game with one tick per move.
    """
    frames = displayed_frames(game)
    next(frames)
    place_snake(game, [(0, 0), (1, 0), (1, 1), (0, 1), (0, 2)], (0, 3))
    result = next(frames)
    colours = np.unique(result[8:].reshape(-1, 4), axis=0)
    np.testing.assert_array_equal(colours, [[0, 0, 0, 255], [255, 84, 70, 255]])
    for _ in range(RESTART_TICKS - 1):
        np.testing.assert_array_equal(next(frames), result)

    next(frames)
    assert game.status == "playing"


@pytest.mark.parametrize("width", range(2, 7))
def test_perfect_play_fills_board(game: Snake, width: int) -> None:
    """Win at every width despite random turns and varying food availability.

    Args:
        game: Isolated game with a seeded random generator.
        width: Segment width selecting the board shape.
    """
    game.width_pixels = width
    game.turn_chance = 100
    game.turn_cooldown = 0
    frames = displayed_frames(game)
    next(frames)
    next(frames)
    assert game.direction != (0, 1)

    game.intelligence = 100
    next(frames)
    assert game.frame_index == 0
    size = game.pixels.size
    with patch.object(Snake, "_draw"):
        for _ in range(size * size):
            previous = game.head_location
            game._tick()
            y, x = game.head_location
            assert abs(y - previous[0]) + abs(x - previous[1]) == 1
            assert (
                np.count_nonzero(game.pixels == State.BODY.state) == game.snake_length - 1
            )
            if game.status != "playing":
                break

    assert game.status == "won"
    assert game.snake_length == size
    assert game.high_score == size - INITIAL_LENGTH
    game._draw()
    result = game.get_content()
    game.stop(StopType.PRIORITY, reset_priority=False)
    game.stop_reason = None
    resumed = displayed_frames(game)
    np.testing.assert_array_equal(next(resumed), result)
    list(islice(resumed, RESTART_TICKS))
    assert game.status == "playing"
    assert game.snake_length == INITIAL_LENGTH

    game.intelligence = 99
    next(resumed)
    assert game.frame_index == 1
    assert game.head_location[0] * game.head_location[1] > 0
