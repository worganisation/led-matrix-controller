"""Check clock placement on the rendered panel and through Home Assistant."""

from __future__ import annotations

from contextlib import closing
from json import loads
from typing import TYPE_CHECKING
from unittest.mock import Mock

import numpy as np
import pytest
from content import AudioVisualiser, Clock, Combination
from content.base import StopType
from content.clock import ClockLayout
from content.setting import ParameterSetting
from utils.helpers import AudioStyle
from utils.mqtt_discovery import register_discovery

if TYPE_CHECKING:
    from pathlib import Path


def test_auto_layout_follows_the_visible_scene(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    mqtt_client: Mock,
) -> None:
    """Move the clock and its brightness mask between scenes within one second.

    Args:
        monkeypatch: Isolate the content registry, clock time and audio input.
        tmp_path: Empty directory for silent visualiser playback.
        mqtt_client: Disconnected broker for changes to the active layers.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    monkeypatch.setattr("utils.helpers._AUDIO_FRAME_DIRECTORY", tmp_path)
    monkeypatch.setattr(Clock, "now_str", Mock(return_value="12:34:56"))
    monkeypatch.setattr(ParameterSetting, "_MQTT_CLIENT", mqtt_client, raising=False)

    clock = Clock(independent_brightness=True, brightness=65)
    audio = AudioVisualiser()
    scene = Combination(content=(audio, clock))

    with closing(iter(scene)) as frames:
        for style, position, shape in (
            (AudioStyle.RAVE, (18, 1), (5, 27)),
            (AudioStyle.BASS_JELLY, (5, 27), (10, 54)),
            (AudioStyle.GODZILLA_VS_KONG, (18, 1), (5, 27)),
        ):
            audio.style = style
            next(frames)
            assert clock.layout is ClockLayout.AUTO
            assert clock.position == position
            assert clock.pixels.shape == shape
            assert clock.pixels.any()

            x, y = position
            height, width = shape
            mask = np.zeros((64, 64), dtype=bool)
            mask[y : y + height, x : x + width] = clock.pixels
            assert scene.clock_override is not None
            level, visible = scene.clock_override
            assert level == 65
            np.testing.assert_array_equal(visible, mask)
            assert np.all(scene.get_content()[mask] == 255)

        clock.layout = ClockLayout.CENTRED
        next(frames)
        assert clock.position == (5, 27)
        assert clock.pixels.shape == (10, 54)

        clock.layout = ClockLayout.AUTO
        next(frames)
        assert clock.position == (18, 1)

        audio.stop(StopType.CANCEL)
        with pytest.raises(StopIteration):
            next(frames)

    next(iter(clock))
    assert clock.position == (5, 27)
    assert clock.pixels.shape == (10, 54)


def test_layout_commands_preserve_custom_geometry(
    monkeypatch: pytest.MonkeyPatch,
    mqtt_client: Mock,
) -> None:
    """Recall fixed and manual layouts from the discovered selector during playback.

    Args:
        monkeypatch: Isolate the clock and hold the displayed time constant.
        mqtt_client: Recorder for discovery and reported layout changes.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    monkeypatch.setattr(Clock, "now_str", Mock(return_value="12:34:56"))
    monkeypatch.setattr(ParameterSetting, "_MQTT_CLIENT", mqtt_client, raising=False)
    clock = Clock()
    for setting in clock.settings.values():
        setting.matrix = Mock()

    register_discovery(mqtt_client, [clock])
    mqtt_client.add_connect_callback.call_args.args[0]()
    config = next(
        loads(call.args[1])
        for call in mqtt_client.publish.call_args_list
        if call.args[0] == "homeassistant/select/mtrxpi_clock_layout/config"
    )
    assert config["default_entity_id"] == "select.mtrxpi_clock_layout"
    assert set(config["options"]) == {"Auto", "Compact", "Centred", "Custom"}

    clock.settings["x_pos"].on_message(25)
    clock.settings["scale"].on_message(1)
    clock.settings["y_pos"].on_message(8)

    with closing(iter(clock)) as frames:
        for layout, position, shape in (
            ("compact", (18, 1), (5, 27)),
            ("centred", (5, 27), (10, 54)),
            ("custom", (25, 8), (5, 27)),
            ("auto", (5, 27), (10, 54)),
        ):
            clock.settings["layout"].on_message(layout)
            next(frames)
            assert clock.position == position
            assert clock.pixels.shape == shape
            assert clock.pixels.any()

            topic, payload = mqtt_client.publish.call_args.args
            assert topic == config["state_topic"]
            assert loads(payload) == layout

        clock.settings["layout"].on_message("custom")
        clock.settings["scale"].on_message(2)
        next(frames)
        assert clock.position == (10, 8)
        assert clock.pixels.shape == (10, 54)

        clock.settings["scale"].on_message(1)
        next(frames)
        assert clock.position == (25, 8)
