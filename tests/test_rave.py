"""Check live Rave controls, musical transitions and visible lighting layers."""

from __future__ import annotations

from json import loads
from typing import TYPE_CHECKING
from unittest.mock import Mock

import numpy as np
import pytest
from content.audio_motion import AudioMotion
from content.audio_scenes.rave import render_rave
from content.audio_scenes.rave.looks import (
    PRESETS,
    Crowd,
    Lighting,
    Look,
    Palette,
    Preset,
    Rave,
    Stage,
    Venue,
)
from content.audio_visualiser import AudioVisualiser
from content.setting import ParameterSetting
from utils.helpers import AudioStyle
from utils.mqtt_discovery import register_discovery

if TYPE_CHECKING:
    from collections.abc import Callable


@pytest.fixture
def visualiser(monkeypatch: pytest.MonkeyPatch, mqtt_client: Mock) -> AudioVisualiser:
    """Set up the real control callbacks with a disconnected transport.

    Args:
        monkeypatch: Isolate the content registry and MQTT singleton.
        mqtt_client: Recorder for commands, state updates and discovery.

    Returns:
        Rave visualiser ready for setting messages.
    """
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    monkeypatch.setattr(ParameterSetting, "_MQTT_CLIENT", mqtt_client, raising=False)
    model = AudioVisualiser(style=AudioStyle.RAVE)
    for setting in model.settings.values():
        setting.matrix = Mock()

    register_discovery(mqtt_client, [model])
    return model


def test_recall_edit_and_replay(
    visualiser: AudioVisualiser,
    mqtt_client: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Recall a show, edit one part, then replay the retained commands out of order.

    Args:
        visualiser: The live mixer.
        mqtt_client: Recorder for retained commands and state.
        monkeypatch: Isolate the second visualiser after a simulated restart.
    """
    announce: Callable[[], None] = mqtt_client.add_connect_callback.call_args.args[0]
    announce()
    configs = {
        payload["unique_id"]: payload
        for call in mqtt_client.publish.call_args_list
        if call.args[0].endswith("/config") and (payload := loads(call.args[1]))
    }
    preset = configs["mtrxpi_audio_visualiser_rave_preset"]
    assert preset["retain"] is False
    assert configs["mtrxpi_audio_visualiser_rave_stage"]["retain"]

    settings = visualiser.settings
    settings["rave_minimum_brightness"].on_message(13)
    settings["rave_beat_intensity"].on_message(76)
    mqtt_client.reset_mock()
    settings["rave_preset"].on_message("the_ritual")
    assert visualiser._look() == PRESETS[Preset.THE_RITUAL]
    assert visualiser._rave.minimum == 13
    assert visualiser._rave.intensity == 76

    retained = {
        call.args[0]: loads(call.args[1])
        for call in mqtt_client.publish.call_args_list
        if call.kwargs.get("retain")
    }
    assert retained[preset["state_topic"]] == "the_ritual"
    for part, value in visualiser._look()._asdict().items():
        config = configs[f"mtrxpi_audio_visualiser_rave_{part}"]
        assert (
            retained[config["command_topic"]] == retained[config["state_topic"]] == value
        )

    settings["rave_venue"].on_message("press_halls")
    assert visualiser.rave_preset is Preset.CUSTOM
    assert visualiser._rave.look == PRESETS[Preset.THE_RITUAL]._replace(
        venue=Venue.PRESS_HALLS,
    )
    retained[settings["rave_venue"].mqtt_topic] = "press_halls"
    monkeypatch.setattr("content.base._CONTENT_STORE", {})
    fresh = AudioVisualiser()
    register_discovery(mqtt_client, [fresh])
    mqtt_client.reset_mock()
    for control in reversed(fresh.settings.values()):
        if control.mqtt_topic in retained:
            control.matrix = Mock()
            control.on_message(retained[control.mqtt_topic])

    assert fresh._rave.look == visualiser._rave.look
    assert fresh.rave_preset is Preset.CUSTOM
    assert all(
        call.args[0].endswith("/state") for call in mqtt_client.publish.call_args_list
    )


def test_random_recall(visualiser: AudioVisualiser) -> None:
    """Random is repeatable and always switches to a different palette.

    Args:
        visualiser: Rave configured with MQTT commands.
    """
    for _ in range(2):
        old = visualiser.rave_palette
        visualiser.settings["rave_preset"].on_message("random")
        assert visualiser._rave.look == visualiser._look()
        assert visualiser.rave_palette is not old
        assert visualiser.rave_preset == visualiser._look().preset


def test_shuffle_waits_for_an_active_kick(visualiser: AudioVisualiser) -> None:
    """Shuffle counts only active playback and waits for music after the deadline.

    Args:
        visualiser: Mixer receiving synthetic FFT frames.
    """
    visualiser.settings["rave_shuffle"].on_message(raw_payload=True)
    quiet = np.zeros(883)
    kick = quiet.copy()
    kick[3] = 1
    visualiser._advance_scene(AudioStyle.BASS_JELLY, quiet, 25, 200)
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is Preset.PRINTWORKS

    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 181)
    assert visualiser.rave_preset is Preset.PRINTWORKS
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset in PRESETS
    assert visualiser.rave_preset is not Preset.PRINTWORKS
    assert visualiser._look() == PRESETS[visualiser.rave_preset]
    assert visualiser._rave.played == 0


def test_automatic_follows_energy() -> None:
    """Escalate lighting on a musical phrase and settle to a quiet rig in silence."""
    rave = Rave(PRESETS[Preset.HEADLINER])
    loud = AudioMotion(beat=3, bass=1, mids=0.95, treble=0.92)
    rave.advance(loud, 2, kick=True, shuffle=False)
    rigs = [rave.automatic]
    loud.beat += 1
    rave.advance(loud, 0.01, kick=True, shuffle=False)
    rigs.append(rave.automatic)
    rave.advance(AudioMotion(), 3, kick=False, shuffle=False)
    rigs.append(rave.automatic)
    assert rigs == [Lighting.HYPNOTIC, Lighting.EUPHORIC, Lighting.HYPNOTIC]


@pytest.mark.parametrize("look", PRESETS.values(), ids=list(PRESETS))
def test_silhouettes_and_backlight(look: Look) -> None:
    """Resolve the audience in silence and raise the stage lights on a kick.

    Args:
        look: Selected named composition.
    """
    rave = Rave(look)
    silent = render_rave(AudioMotion(), rave)
    peak = render_rave(
        AudioMotion(kick=1, bass=0.8, lift=0.45, mids=0.55, treble=0.3),
        rave,
    )
    assert np.ptp(silent[46:, :, :3]) > 5
    assert 0 < silent[:, :, :3].max() <= 51
    assert peak[25:41, :, :3].mean() > silent[25:41, :, :3].mean() * 2
    assert np.all(peak[:, :, 3] == 255)

    rave.minimum = 0
    assert render_rave(AudioMotion(), rave)[:, :, :3].max() == 0
    rave.minimum = 34
    rave.intensity = 0
    muted = render_rave(AudioMotion(kick=1), rave)
    assert muted[:, :, :3].max() <= 87


def test_wall_separates_low_and_high_notes() -> None:
    """Move a lit column across the stage by changing only the input frequency."""
    rave = Rave(PRESETS[Preset.SUB_ZERO], minimum=100)
    frames = []
    for hz in (75, 12000):
        motion = AudioMotion()
        magnitudes = np.zeros(883)
        magnitudes[hz // 25] = 1
        motion.advance(magnitudes, 25, 0.15)
        frames.append(render_rave(motion, rave))

    low, high = frames
    assert low[16:27, 13:16, :3].mean() > high[16:27, 13:16, :3].mean()
    assert high[16:27, 49:52, :3].mean() > low[16:27, 49:52, :3].mean()


def test_composable_layers(visualiser: AudioVisualiser) -> None:
    """Each custom control changes the rendered scene without dropping the other layers.

    Args:
        visualiser: Mixer receiving individual edits.
    """
    motion = AudioMotion(kick=0.6, bass=0.8, mids=0.5, lift=0.25, treble=0.3)
    frame = render_rave(motion, visualiser._rave)
    for part, value in (
        ("crowd", Crowd.NONE),
        ("stage", Stage.GIANT_EYE),
        ("lighting", Lighting.EUPHORIC),
        ("venue", Venue.THE_VOID),
        ("palette", Palette.MONOCHROME),
    ):
        visualiser.settings[f"rave_{part}"].on_message(value.value)
        updated = render_rave(motion, visualiser._rave)
        assert np.any(frame != updated)
        frame = updated

    np.testing.assert_array_equal(frame[:, :, 0], frame[:, :, 1])
    np.testing.assert_array_equal(frame[:, :, 1], frame[:, :, 2])
    assert visualiser._rave.look.crowd is Crowd.NONE
