"""Exercise interrupted combinations with real child iterators."""

from __future__ import annotations

from functools import partial
from itertools import islice
from threading import RLock
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock, patch

import pytest
from content import Clock, Combination, GifViewer, RainingGrid, Snake, base
from content.base import StopType
from content.print_progress import PrintProgress
from content.raining_grid import State
from models.matrix import ContentQueue, Matrix
from utils import const

if TYPE_CHECKING:
    from models.matrix import ContentParameters
    from utils.mqtt import MqttClient


def test_clock_and_rain_resume_after_alert(
    monkeypatch: pytest.MonkeyPatch,
    mqtt_client: MqttClient,
) -> None:
    """Both requested backgrounds resume after their real generators are interrupted."""
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    rain = RainingGrid(priority=10)
    clock = Clock(priority=15)
    combination = Combination(content=(clock, rain), priority=10)

    matrix = Mock(spec=Matrix)
    matrix._content_lock = RLock()
    matrix.COMBINATION_OVERRIDES = Matrix.COMBINATION_OVERRIDES
    matrix._content_queue = ContentQueue(mqtt_client, "/test/queue")
    matrix.content_works_with = {RainingGrid: {Clock}, Clock: {RainingGrid}}
    for method in (
        "_attempt_combination",
        "_content_works_with",
        "_sort_content",
        "_interrupt_for_queued_content",
    ):
        getattr(matrix, method).side_effect = partial(getattr(Matrix, method), matrix)

    matrix.current_content = combination
    alert = Mock(spec=GifViewer, id="alert", priority=1, stop_reason=None)
    matrix._content = {"alert": alert}
    parameters = cast("ContentParameters", {})
    frames = iter(combination)
    resumed_frames = None

    try:
        next(frames)
        rain_frame_before_alert = rain.frame_index
        Matrix._queue_content_message(
            matrix,
            {"id": "alert", "priority": 1, "parameters": parameters},
        )
        assert combination.stop_reason is StopType.PRIORITY

        frames.close()
        Matrix._handle_content_stop(matrix, parameters, Mock())
        assert Matrix._get_next_content(matrix)[0] is alert

        resumed, _ = Matrix._get_next_content(matrix)
        assert resumed is combination
        assert isinstance(resumed, Combination)
        resumed.stop_reason = None
        resumed_frames = iter(resumed)
        next(resumed_frames)

        assert resumed.content_ids == ("clock", "raining-grid")
        assert clock.active
        assert rain.active
        assert clock.pixels.any()
        assert rain.frame_index > rain_frame_before_alert
        assert clock.priority == 15
        assert rain.priority == 10
    finally:
        frames.close()
        if resumed_frames is not None:
            resumed_frames.close()

        rain._stop_rules_thread()


@pytest.fixture
def layer_matrix(monkeypatch: pytest.MonkeyPatch, mqtt_client: MqttClient) -> Matrix:
    """Build a scheduler with manual frame advancement.

    Args:
        monkeypatch: Isolate content registration and worker startup.
        mqtt_client: Disconnected controller client.

    Returns:
        Matrix with three compatible layers and an incompatible game.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(Matrix, "_start_content_thread", Mock())
    with patch("models.matrix.mtrx.RGBMatrix", return_value=Mock(width=64, height=64)):
        return Matrix(
            mqtt_client=mqtt_client,
            content_works_with={
                Clock: {PrintProgress, RainingGrid},
                RainingGrid: {Clock, PrintProgress},
                PrintProgress: {Clock, RainingGrid},
            },
        )


@pytest.mark.parametrize("interrupt", [False, True])
def test_remove_rain_over_clock(layer_matrix: Matrix, interrupt: bool) -> None:
    """Remove the rain layer cleanly even when another request interrupts the wilt.

    Args:
        layer_matrix: Controller with a disconnected MQTT client.
        interrupt: Preempt the combination during the first frame of decay.
    """
    rain, clock = RainingGrid(priority=10), Clock(priority=15)
    combination = Combination(content=(clock, rain), priority=10)
    layer_matrix.register_content(combination, clock, rain)
    layer_matrix.current_content = combination
    frames = iter(combination)

    try:
        next(frames)
        rain.pixels[:, 0] = State.MATURE_PLANT.state
        layer_matrix.request_content({"id": rain.id, "priority": None})

        next(frames)
        assert rain.pixels[0, 0] == State.DYING_PLANT.state
        assert clock.active

        if interrupt:
            combination.stop(StopType.PRIORITY, reset_priority=False)

        for _ in islice(frames, const.TICKS_PER_SECOND):
            assert clock.active

        if not interrupt:
            assert combination.content_ids == (clock.id,)

        assert not rain.pixels.any()
        assert rain.effective_rain_chance == rain.rain_chance
    finally:
        frames.close()


@pytest.mark.parametrize("ending", ["cancel", "expire", "renew", "renew_after_edit"])
def test_layer_departure_reconsiders_waiting_game(
    layer_matrix: Matrix,
    ending: str,
) -> None:
    """Schedule Snake between a high-priority layer and its surviving backgrounds.

    Args:
        layer_matrix: Matrix with manually advanced frames.
        ending: How the progress layer leaves or renews its request.
    """
    renewing = ending.startswith("renew")
    rain, clock, progress = RainingGrid(), Clock(), PrintProgress()
    combination, game = Combination(), Snake()
    layer_matrix.register_content(combination, clock, rain, progress, game)
    progress.update_progress(50)
    layer_matrix.request_content({"id": clock.id, "priority": 15})
    layer_matrix.request_content({"id": rain.id, "priority": 20})
    selected, parameters = layer_matrix._get_next_content()
    assert selected is combination
    layer_matrix.current_content = combination
    combination.stop_reason = None
    frames = iter(combination)

    try:
        next(frames)
        assert combination.priority == 4
        if not renewing:
            layer_matrix.request_content({"id": game.id, "priority": 8})

        assert combination.active

        if ending == "expire":
            progress.enabled = False
        else:
            progress.update_progress(None)
            if ending == "renew_after_edit":
                layer_matrix.request_content({"id": clock.id, "priority": 16})

            if renewing:
                progress.update_progress(75)

        with pytest.raises(StopIteration):
            next(frames)

        layer_matrix._handle_content_stop(parameters, Mock())
        if not renewing:
            assert combination.priority == 15
            assert layer_matrix._get_next_content()[0] is game

        assert layer_matrix._get_next_content()[0] is combination
        combination.stop_reason = None
        frames = iter(combination)
        next(frames)
        assert rain.active
        assert clock.active
        if renewing:
            assert combination.priority == 4
            assert progress.active
            assert progress.id in combination.content_ids
        else:
            assert set(combination.content_ids) == {clock.id, rain.id}

        assert layer_matrix._content_queue.empty()
    finally:
        frames.close()
        rain._stop_rules_thread()


def test_cancel_before_first_frame(layer_matrix: Matrix) -> None:
    """Start only the surviving layers when cancellation precedes rendering.

    Args:
        layer_matrix: Controller between selection and the first frame.
    """
    rain, clock, progress = (
        RainingGrid(priority=20),
        Clock(priority=15),
        PrintProgress(priority=4),
    )
    combination = Combination(content=(clock, rain, progress), priority=4)
    layer_matrix.register_content(combination, clock, rain, progress)
    layer_matrix.current_content = combination
    combination.active = True
    progress.update_progress(50)
    layer_matrix.request_content({"id": progress.id, "priority": None})
    frames = iter(combination)

    try:
        next(frames)
        assert combination.priority == 15
        assert set(combination.content_ids) == {clock.id, rain.id}
    finally:
        frames.close()
        rain._stop_rules_thread()
