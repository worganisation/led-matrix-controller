"""Check repeated dynamic frames against native front and back buffer ownership."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import numpy as np
from content import Combination
from models.matrix import Matrix
from utils import mtrx

if TYPE_CHECKING:
    import pytest
    from utils.mqtt import MqttClient


def test_repeated_frame_ownership(
    mqtt_client: MqttClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the drawing buffer private and refresh on pixel or brightness changes.

    Args:
        mqtt_client: Disconnected MQTT client.
        monkeypatch: Select the native display path.
    """
    monkeypatch.setattr(mtrx, "EMULATED", False)
    driver = Mock(width=64, height=64)
    left = driver.CreateFrameCanvas.return_value
    right = Mock()
    front: mtrx.Canvas = right
    displayed: list[mtrx.Canvas] = []

    def exchange(canvas: mtrx.Canvas) -> mtrx.Canvas:
        """Simulate a native swap, including re-presenting the visible canvas.

        Args:
            canvas: Requested front buffer.

        Returns:
            The previously displayed buffer.
        """
        nonlocal front
        previous, front = front, canvas
        displayed.append(canvas)
        return previous

    driver.SwapOnVSync.side_effect = exchange
    with patch("models.matrix.mtrx.RGBMatrix", return_value=driver):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    pixels = np.full((2, 2, 4), 255, dtype=np.uint8)
    scene = Mock(
        spec=Combination,
        id="combination",
        priority=3.0,
        is_sleeping=False,
        width=2,
        height=2,
        position=(0, 0),
        clock_override=None,
    )
    scene.get_content.return_value = pixels
    matrix._current_content = scene

    matrix.set_image_swap_canvas()
    matrix.set_image_swap_canvas()
    assert matrix.canvas is right

    pixels[0, 0, 0] = 50
    matrix.set_image_swap_canvas()
    assert displayed == [left, left, right]
    assert left.SetImage.call_count == right.SetImage.call_count == 1
    assert right.SetImage.call_args.args[0].getpixel((0, 0)) == (50, 255, 255)

    matrix.brightness = 30
    matrix.set_image_swap_canvas()
    assert front is left

    mask = np.eye(2, dtype=np.bool_)
    scene.clock_override = 80, mask
    matrix.set_image_swap_canvas()
    matrix.set_image_swap_canvas()
    assert front is right
    assert right.SetPixel.call_count == 2

    mask[1, 1] = False
    matrix.set_image_swap_canvas()
    left.SetPixel.assert_called_once_with(0, 0, 255, 255, 255)

    scene.clock_override = 45, mask
    matrix.set_image_swap_canvas()
    assert displayed == [left, left, right, left, right, right, left, right]
    assert scene.get_content.call_count == matrix.tick == 8


def test_repeat_after_interruption(
    mqtt_client: MqttClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Resume a dynamic image after a prepared alert and a blank panel.

    Args:
        mqtt_client: Disconnected MQTT client.
        monkeypatch: Select the native display path.
    """
    monkeypatch.setattr(mtrx, "EMULATED", False)
    driver = Mock(width=64, height=64)
    with patch("models.matrix.mtrx.RGBMatrix", return_value=driver):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    scene = Mock(id="snake", priority=5.0, width=1, height=1, position=(0, 0))
    scene.get_content.return_value = np.array([[[0, 128, 10, 255]]], dtype=np.uint8)
    matrix._current_content = scene
    matrix.set_image_swap_canvas()
    matrix._current_content = Mock()
    matrix.get_canvas_swap_canvas()
    matrix._current_content = scene
    matrix.set_image_swap_canvas()
    matrix.clear_matrix()
    matrix._current_content = scene
    matrix.set_image_swap_canvas()

    assert driver.SwapOnVSync.return_value.SetImage.call_count == 2
    assert matrix.tick == 5
