"""Check repeated dynamic frames against native front and back buffer ownership."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import numpy as np
import pytest
from content import Combination, ImageViewer
from models.matrix import Matrix
from PIL import Image
from utils import mtrx

if TYPE_CHECKING:
    from utils.mqtt import MqttClient


@pytest.fixture
def panel(
    mqtt_client: MqttClient,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Matrix, list[Mock]]:
    """Simulate native buffer exchange, including a swap with the current front.

    Args:
        mqtt_client: Disconnected MQTT client.
        monkeypatch: Select the native display path.

    Returns:
        Matrix and the sequence of canvases presented to the driver.
    """
    monkeypatch.setattr(mtrx, "EMULATED", False)
    driver = Mock(width=64, height=64)
    driver.CreateFrameCanvas.side_effect = Mock
    displayed: list[Mock] = []

    def exchange(canvas: Mock) -> Mock:
        """Present one canvas and return the previously displayed buffer.

        Args:
            canvas: Requested front buffer.

        Returns:
            The previous front, including when the same buffer is presented twice.
        """
        previous = displayed[-1] if displayed else Mock()
        displayed.append(canvas)
        return previous

    driver.SwapOnVSync.side_effect = exchange
    with patch("models.matrix.mtrx.RGBMatrix", return_value=driver):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    return matrix, displayed


def test_repeated_frame_ownership(panel: tuple[Matrix, list[Mock]]) -> None:
    """Keep the drawing buffer private and refresh on pixel or brightness changes.

    Args:
        panel: Matrix and the canvases presented to its simulated driver.
    """
    matrix, displayed = panel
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
    assert matrix.canvas is not displayed[-1]

    pixels[0, 0, 0] = 50
    matrix.set_image_swap_canvas()
    left, _, right = displayed
    assert left is not right
    assert displayed == [left, left, right]
    assert left.SetImage.call_count == right.SetImage.call_count == 1
    assert right.SetImage.call_args.args[0].getpixel((0, 0)) == (50, 255, 255)

    matrix.brightness = 30
    matrix.set_image_swap_canvas()
    assert displayed[-1] is left

    mask = np.eye(2, dtype=np.bool_)
    scene.clock_override = 80, mask
    matrix.set_image_swap_canvas()
    matrix.set_image_swap_canvas()
    assert displayed[-1] is right
    assert right.SetPixel.call_count == 2

    mask[1, 1] = False
    matrix.set_image_swap_canvas()
    left.SetPixel.assert_called_once_with(0, 0, 255, 255, 255)

    scene.clock_override = 45, mask
    matrix.set_image_swap_canvas()
    assert displayed == [left, left, right, left, right, right, left, right]
    assert scene.get_content.call_count == matrix.tick == 8


def test_repeat_after_interruption(panel: tuple[Matrix, list[Mock]]) -> None:
    """Resume drawing, blank the panel and replay a repeated prepared alert.

    Args:
        panel: Matrix and the canvases presented to its simulated driver.
    """
    matrix, displayed = panel
    scene = Mock(id="snake", priority=5.0, width=1, height=1, position=(0, 0))
    pixels = np.array([[[0, 128, 10, 255]]], dtype=np.uint8)
    scene.get_content.return_value = pixels
    matrix._current_content = scene
    matrix.set_image_swap_canvas()
    first = displayed[-1]

    alert = Mock(id="bell", priority=1.0)
    prepared = matrix.new_canvas(Image.new("RGB", (64, 64), "red"))
    alert.get_content.return_value = prepared
    matrix._current_content = alert
    matrix.get_canvas_swap_canvas()
    matrix.get_canvas_swap_canvas()

    matrix._current_content = scene
    matrix.set_image_swap_canvas()
    resumed = displayed[-1]
    assert len({first, prepared, resumed}) == 3
    assert resumed.SetImage.call_args.args[0].getpixel((0, 0)) == (0, 128, 10)

    matrix.set_image_swap_canvas()
    pixels[0, 0, 1] = 200
    matrix.set_image_swap_canvas()
    assert first.SetImage.call_args.args[0].getpixel((0, 0)) == (0, 200, 10)

    matrix._current_content = alert
    matrix.get_canvas_swap_canvas()
    matrix.get_canvas_swap_canvas()
    assert displayed[-1].SetImage.call_args.args[0].getpixel((0, 0)) == (255, 0, 0)

    matrix.clear_matrix()
    resumed.Clear.assert_called_once_with()
    matrix._current_content = scene
    matrix.set_image_swap_canvas()
    assert first.SetImage.call_count == 3
    assert displayed == [
        first,
        prepared,
        prepared,
        resumed,
        resumed,
        first,
        prepared,
        prepared,
        resumed,
        first,
    ]
    assert matrix.tick == 10


def test_sleeping_image_refresh(panel: tuple[Matrix, list[Mock]]) -> None:
    """Re-encode a still image when its brightness changes during sleep.

    Args:
        panel: Matrix and the canvases presented to its simulated driver.
    """
    matrix, displayed = panel
    image = Image.new("RGB", (64, 64), "blue")
    still = Mock(spec=ImageViewer, id="door", priority=2.0, image=image, is_sleeping=True)
    still.get_content.return_value = matrix.new_canvas(image)
    matrix._current_content = still
    matrix.get_canvas_swap_canvas()

    matrix.brightness = 30
    matrix.brightness = 50
    prepared, dim, bright = displayed
    assert len({prepared, dim, bright}) == 3

    for canvas in (dim, bright):
        canvas.SetImage.assert_called_once()
        assert canvas.SetImage.call_args.args[0] is image
