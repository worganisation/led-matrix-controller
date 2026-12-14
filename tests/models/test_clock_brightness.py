"""Check absolute clock brightness and layer ownership."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import numpy as np
import pytest
from content import Clock, Combination, base
from content.current_print import CurrentPrint
from models.matrix import Matrix
from utils import mtrx

if TYPE_CHECKING:
    from utils.mqtt import MqttClient


@pytest.mark.parametrize(("panel", "level"), [(20, 80), (80, 20)])
def test_visible_clock_pixels(
    monkeypatch: pytest.MonkeyPatch,
    mqtt_client: MqttClient,
    panel: int,
    level: int,
) -> None:
    """Keep white background and foreground pixels at panel brightness.

    Args:
        monkeypatch: Isolate the registry and select the Pi drawing path.
        mqtt_client: Local broker double.
        panel: Brightness for ordinary pixels.
        level: Requested clock brightness.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    monkeypatch.setattr(mtrx, "EMULATED", False)
    driver = Mock(width=64, height=64)
    with patch("models.matrix.mtrx.RGBMatrix", return_value=driver):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    matrix.brightness = panel
    clock = Clock()
    matrix.register_content(clock)
    clock.settings["brightness"].on_message(level)
    clock.settings["brightness"].on_message(raw_payload=False)
    assert clock.brightness == level

    clock.settings["independent_brightness"].on_message(raw_payload=True)
    clock.pixels[0, :2] = 1
    x, y = clock.position

    background = CurrentPrint()
    background.pixels = np.full((64, 64, 4), 255)
    combo = Combination(content=(background, clock))
    combo._composite(background)
    combo._composite(clock)
    foreground = Mock(IS_OPAQUE=False, position=(x, y))
    foreground.get_content.return_value = np.full((1, 1, 4), 255)
    combo._composite(foreground)

    matrix._current_content = combo
    canvas = driver.CreateFrameCanvas.return_value
    driver.SwapOnVSync.return_value = canvas
    canvas.brightness = panel
    levels: list[int] = []
    canvas.SetPixel.side_effect = lambda *_: levels.append(canvas.brightness)
    matrix.set_image_swap_canvas()

    assert levels == [level]
    canvas.SetPixel.assert_called_once_with(x + 1, y, 255, 255, 255)
    assert canvas.brightness == panel

    clock.settings["independent_brightness"].on_message(raw_payload=False)
    matrix._current_content = clock
    matrix.set_image_swap_canvas()
    image = canvas.SetImage.call_args.args[0]
    assert image.getpixel((x, y)) == (255, 255, 255)
    assert image.getpixel((x + 2, y)) == (0, 0, 0)
    assert levels == [level]


def test_clock_emulator(
    monkeypatch: pytest.MonkeyPatch,
    mqtt_client: MqttClient,
) -> None:
    """Check a real clock frame and the emulator's swap-time multiplier.

    Args:
        monkeypatch: Isolate the clock registry and select emulator rendering.
        mqtt_client: Local broker double.
    """
    monkeypatch.setattr(base, "_CONTENT_STORE", {})
    options = mtrx.RGBMatrixOptions()
    adapter = Mock()
    monkeypatch.setattr(options, "display_adapter", adapter)
    with patch("models.matrix.mtrx.RGBMatrixOptions", return_value=options):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    matrix.brightness = 20
    clock = Clock(scale=1, independent_brightness=True, brightness=80)
    next(iter(clock))
    matrix._current_content = clock
    matrix.set_image_swap_canvas()

    pixels = adapter.get_instance.return_value.draw_to_screen.call_args.args[0]
    x, y = clock.position
    expected = np.zeros((64, 64), dtype=np.uint8)
    expected[y : y + clock.height, x : x + clock.width] = clock.pixels * 204
    np.testing.assert_array_equal(pixels, np.repeat(expected[:, :, None], 3, axis=2))
    assert matrix.canvas.brightness == 20
