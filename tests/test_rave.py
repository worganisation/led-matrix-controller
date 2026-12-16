"""Check live Rave controls, musical transitions and visible lighting layers."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from json import loads
from threading import Event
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
    ShuffleMode,
    ShuffleSource,
    Stage,
    Venue,
)
from content.audio_visualiser import AudioVisualiser
from content.setting import ParameterSetting
from utils.helpers import AudioStyle
from utils.mqtt_discovery import register_discovery

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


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

    for part, choices in (("crowd", Crowd), ("stage", Stage)):
        config = configs[f"mtrxpi_audio_visualiser_rave_{part}"]
        assert config["retain"]
        assert config["options"] == [
            choice.value.replace("_", " ").title() for choice in choices
        ]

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


def test_replay_empty_floor_as_sparse(
    visualiser: AudioVisualiser,
    mqtt_client: Mock,
) -> None:
    """Restore a saved empty floor as a sparse crowd and report it to Home Assistant.

    Args:
        visualiser: Mixer receiving the retained crowd command.
        mqtt_client: Recorder for the subscription and published state.
    """
    crowd = visualiser.settings["rave_crowd"]
    crowd.subscribe(mqtt_client)
    replay: Callable[[str], None] = mqtt_client.add_topic_callback.call_args.kwargs[
        "retained_callback"
    ]
    replay("none")

    assert visualiser.rave_crowd is visualiser._rave.look.crowd is Crowd.SPARSE
    topic, payload = mqtt_client.publish.call_args.args
    assert topic == crowd.state_topic
    assert loads(payload) == "sparse"
    assert mqtt_client.publish.call_args.kwargs["retain"]


def test_custom_reports_the_actual_mix(
    visualiser: AudioVisualiser,
    mqtt_client: Mock,
) -> None:
    """Keep Custom as an indicator for both named and hand-edited shows.

    Args:
        visualiser: Rave controls connected to discovery.
        mqtt_client: Recorder for published state.
    """
    preset = visualiser.settings["rave_preset"]
    for expected in (Preset.PRINTWORKS, Preset.CUSTOM):
        if expected is Preset.CUSTOM:
            visualiser.settings["rave_stage"].on_message("eclipse")

        before = visualiser._look()
        preset.on_message("custom")
        assert visualiser._rave.look == visualiser._look() == before
        assert visualiser.rave_preset is before.preset is expected
        topic, payload = mqtt_client.publish.call_args.args
        assert topic == preset.state_topic
        assert loads(payload) == expected


def test_manual_edit_during_shuffle(
    visualiser: AudioVisualiser,
    mqtt_client: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apply a live edit arriving between the first and last retained show parts.

    Args:
        visualiser: Active Rave visualiser with a timed shuffle.
        mqtt_client: Transport recording retained commands and states.
        monkeypatch: Select a show that changes every part.
    """
    settings = visualiser.settings
    show = PRESETS[Preset.THE_RITUAL]
    monkeypatch.setattr("content.audio_scenes.rave.looks.choice", Mock(return_value=show))
    settings["rave_shuffle"].on_message("timed")
    visualiser._advance_scene(AudioStyle.RAVE, np.zeros(883), 25, 181)
    palette = settings["rave_palette"]
    palette.subscribe(mqtt_client)
    edit: Callable[[str], None] = mqtt_client.add_topic_callback.call_args.args[1]
    assert mqtt_client.add_topic_callback.call_args.kwargs["no_local"]

    arrived = Event()
    recalling = Event()
    retained: dict[str, str] = {}

    def publish(topic: str, payload: str, **options: object) -> None:
        """Pause recall after the venue until the external palette command arrives.

        Args:
            topic: Setting command or state topic.
            payload: JSON-encoded value.
            **options: Publish flags including retention.
        """
        if options.get("retain"):
            retained[topic] = loads(payload)

        if topic == settings["rave_venue"].mqtt_topic:
            recalling.set()
            assert arrived.wait(2)

    def edit_palette() -> None:
        """Deliver the manual command while the renderer is publishing the venue."""
        assert recalling.wait(2)
        retained[palette.mqtt_topic] = "inferno"
        arrived.set()
        edit("inferno")

    mqtt_client.publish.side_effect = publish
    kick = np.zeros(883)
    kick[3] = 1
    with ThreadPoolExecutor(max_workers=1) as pool:
        command = pool.submit(edit_palette)
        visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
        command.result(timeout=2)

    expected = show._replace(palette=Palette.INFERNO)
    assert visualiser._rave.look == visualiser._look() == expected
    assert visualiser.rave_preset is expected.preset is Preset.CUSTOM
    assert retained[f"{settings['rave_preset'].mqtt_topic}/state"] == Preset.CUSTOM

    for part, value in expected._asdict().items():
        setting = settings[f"rave_{part}"]
        assert (
            retained[setting.mqtt_topic]
            == retained[f"{setting.mqtt_topic}/state"]
            == value
        )


@pytest.mark.parametrize("preset", list(PRESETS))
def test_preset_recall_with_auto_lighting(
    visualiser: AudioVisualiser,
    preset: Preset,
) -> None:
    """Keep each show's identity when Auto takes over its lighting.

    Args:
        visualiser: Mixer receiving the discovered MQTT commands.
        preset: Named show to recall and adjust.
    """
    visualiser.settings["rave_preset"].on_message(preset.value)
    assert visualiser._rave.look == PRESETS[preset]

    visualiser.settings["rave_lighting"].on_message("auto")
    assert visualiser._rave.look == PRESETS[preset]._replace(lighting=Lighting.AUTO)
    assert visualiser.rave_preset is preset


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


def test_shuffle_commands(visualiser: AudioVisualiser, mqtt_client: Mock) -> None:
    """Round-trip shuffle commands and retained switch values through discovery.

    Args:
        visualiser: Mixer with the registered setting.
        mqtt_client: Recorder for retained discovery and state messages.
    """
    announce: Callable[[], None] = mqtt_client.add_connect_callback.call_args.args[0]
    announce()
    setting = visualiser.settings["rave_shuffle"]
    messages = {
        call.args[0]: loads(call.args[1])
        for call in mqtt_client.publish.call_args_list
        if "rave_shuffle" in call.args[0] or "rave-shuffle" in call.args[0]
    }
    config = messages["homeassistant/select/mtrxpi_audio_visualiser_rave_shuffle/config"]
    assert config["options"] == ["Off", "Timed", "Track Change", "Auto"]
    assert config["command_topic"] == setting.mqtt_topic

    for command, mode in (
        (True, ShuffleMode.TIMED),
        (False, ShuffleMode.OFF),
        *((mode.value, mode) for mode in ShuffleMode),
    ):
        setting.on_message(command)
        assert visualiser.rave_shuffle is mode
        state_topic, payload = mqtt_client.publish.call_args.args
        assert state_topic == config["state_topic"]
        assert loads(payload) == mode.value

    source = messages[
        "homeassistant/select/mtrxpi_audio_visualiser_rave_shuffle_source/config"
    ]
    assert source["options"] == ["Presets", "Random", "Mixed"]
    assert messages[source["state_topic"]] == ShuffleSource.PRESETS

    for selection in ShuffleSource:
        visualiser.settings["rave_shuffle_source"].on_message(selection.value)
        assert visualiser.rave_shuffle_source is selection
        state_topic, payload = mqtt_client.publish.call_args.args
        assert state_topic == source["state_topic"]
        assert loads(payload) == selection.value

    timeout = messages[
        "homeassistant/number/mtrxpi_audio_visualiser_rave_shuffle_timeout/config"
    ]
    assert (timeout["min"], timeout["max"], timeout["step"]) == (0, 120, 1)
    assert timeout["unit_of_measurement"] == "s"
    assert messages[timeout["state_topic"]] == 2

    for value in (0, 15, 120):
        visualiser.settings["rave_shuffle_timeout"].on_message(value)
        assert visualiser.rave_shuffle_timeout == value
        state_topic, payload = mqtt_client.publish.call_args.args
        assert state_topic == timeout["state_topic"]
        assert loads(payload) == value


def test_mixed_shuffle_selects_a_source_per_cue(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Alternate between a generated mix and a named show without waiting for bass.

    Args:
        visualiser: Mixer receiving timed cues in silence.
        monkeypatch: Fix the two source draws and their resulting shows.
    """
    named = PRESETS[Preset.STAGE_DIVE]
    generated = named._replace(crowd=Crowd.HEART_HANDS)
    monkeypatch.setattr(
        "content.audio_scenes.rave.looks.choice",
        Mock(side_effect=[ShuffleSource.RANDOM, ShuffleSource.PRESETS, named]),
    )
    monkeypatch.setattr(
        "content.audio_scenes.rave.looks.random_look",
        Mock(return_value=generated),
    )
    visualiser.settings["rave_shuffle_source"].on_message("mixed")
    visualiser.settings["rave_shuffle_timeout"].on_message(0)
    visualiser.settings["rave_shuffle"].on_message("timed")

    for look in (generated, named):
        visualiser._advance_scene(AudioStyle.RAVE, np.zeros(883), 25, 180)
        assert visualiser._rave.look == visualiser._look() == look
        assert visualiser.rave_preset is look.preset


def test_random_shuffle_timeout(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Generate a fresh mix at the configured deadline and retain Auto lighting.

    Args:
        visualiser: Mixer configured for timed shuffles.
        monkeypatch: Pick a specific crowd from the random generator's choices.
    """

    def choose(options: Sequence[str]) -> str:
        """Choose glow sticks when offered.

        Args:
            options: Available values for one part of the show.

        Returns:
            The glow stick crowd or the first available option.
        """
        return Crowd.GLOW_STICKS if Crowd.GLOW_STICKS in options else options[0]

    monkeypatch.setattr("content.audio_scenes.rave.looks.choice", choose)
    visualiser.settings["rave_lighting"].on_message("auto")
    visualiser.settings["rave_shuffle_source"].on_message("random")
    visualiser.settings["rave_shuffle_timeout"].on_message(120)
    visualiser.settings["rave_shuffle"].on_message("timed")
    original = visualiser._look()
    quiet = np.zeros(883)

    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 180)
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 119)
    assert visualiser._look() == original

    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)
    assert visualiser.rave_palette is not original.palette
    assert visualiser._rave.look.crowd is visualiser.rave_crowd is Crowd.GLOW_STICKS
    assert visualiser.rave_lighting is Lighting.AUTO
    assert visualiser.rave_preset is visualiser._look().preset


@pytest.mark.parametrize("mode", [ShuffleMode.TIMED, ShuffleMode.TRACK_CHANGE])
def test_shuffle_now_consumes_pending_cue(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
    mode: ShuffleMode,
) -> None:
    """Press during a kick wait and start the next timer or track from that press.

    Args:
        visualiser: Rave mixer with an active show.
        monkeypatch: Keep playback reports fresh and select predictable mixes.
        mode: Automatic cue that becomes due before the press.
    """
    monkeypatch.setattr("content.audio_visualiser.time", Mock(return_value=100))
    mixes = [PRESETS[Preset.ONE_LOVE], PRESETS[Preset.STAGE_DIVE]]
    monkeypatch.setattr(
        "content.audio_scenes.rave.looks.random_look",
        Mock(side_effect=mixes),
    )
    visualiser.active = True
    visualiser.receive_track({"track": "a" * 64, "expires": 190})
    visualiser.settings["rave_lighting"].on_message("auto")
    visualiser.settings["rave_shuffle_source"].on_message("random")
    visualiser.settings["rave_shuffle"].on_message(mode.value)
    visualiser.receive_track({"track": "b" * 64, "expires": 190})
    quiet = np.zeros(883)
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 180)
    assert visualiser._rave.kick_wait == 0

    visualiser.shuffle_rave_now()
    assert visualiser._rave.look == mixes[0]._replace(lighting=Lighting.AUTO)
    assert visualiser.rave_shuffle is mode
    assert visualiser.rave_shuffle_source is ShuffleSource.RANDOM

    kick = quiet.copy()
    kick[3] = 1
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 179)
    assert visualiser.rave_preset is Preset.ONE_LOVE

    visualiser.receive_track({"track": "c" * 64, "expires": 190})
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 1)
    assert visualiser._rave.look == mixes[1]._replace(lighting=Lighting.AUTO)


def test_shuffle_waits_for_an_active_kick(visualiser: AudioVisualiser) -> None:
    """Shuffle counts only active playback and waits for music after the deadline.

    Args:
        visualiser: Mixer receiving synthetic FFT frames.
    """
    visualiser.settings["rave_shuffle"].on_message("timed")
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


@pytest.mark.parametrize("mode", [ShuffleMode.TRACK_CHANGE, ShuffleMode.AUTO])
def test_track_change_on_first_kick(
    visualiser: AudioVisualiser,
    mode: ShuffleMode,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ignore duplicate reports and pauses, then switch once on the next song's kick.

    Args:
        visualiser: Mixer receiving synthetic bass transients.
        mode: Track-aware shuffle setting.
        monkeypatch: Freeze the clock for deterministic expiry.
    """
    monkeypatch.setattr("content.audio_visualiser.time", Mock(return_value=100))
    visualiser.settings["rave_shuffle"].on_message(mode)
    visualiser.settings["rave_lighting"].on_message("auto")
    quiet = np.zeros(883)
    kick = quiet.copy()
    kick[3] = 1

    for track in ("a" * 64, None, "a" * 64):
        visualiser.receive_track({"track": track, "expires": 190})
        visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)
        visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
        assert visualiser.rave_preset is Preset.PRINTWORKS

    visualiser.receive_track({"track": "b" * 64, "expires": 190})
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)
    assert visualiser.rave_preset is Preset.PRINTWORKS

    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    new_show = visualiser.rave_preset
    assert new_show in PRESETS
    assert new_show is not Preset.PRINTWORKS
    assert visualiser._look() == PRESETS[new_show]._replace(lighting=Lighting.AUTO)

    visualiser.receive_track({"track": "b" * 64, "expires": 250})
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 181)
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is new_show


def test_track_change_times_out_once(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Change shows after two quiet seconds even if the track update is repeated.

    Args:
        visualiser: Mixer receiving track fingerprints.
        monkeypatch: Keep both track reports fresh.
    """
    monkeypatch.setattr("content.audio_visualiser.time", Mock(return_value=100))
    visualiser.receive_track({"track": "a" * 64, "expires": 190})
    visualiser.settings["rave_shuffle"].on_message("track_change")
    quiet = np.zeros(883)

    visualiser.receive_track({"track": "b" * 64, "expires": 190})
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1.5)
    assert visualiser.rave_preset is Preset.PRINTWORKS

    visualiser.receive_track({"track": "b" * 64, "expires": 250})
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 0.5)
    show = visualiser.rave_preset
    assert show in PRESETS
    assert show is not Preset.PRINTWORKS

    kick = quiet.copy()
    kick[3] = 1
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is show


def test_auto_falls_back_only_while_metadata_is_missing(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Expire lost playback reports and return to track timing when they resume.

    Args:
        visualiser: Mixer receiving synthetic FFT frames.
        monkeypatch: Move past the last renewal without real delays.
    """
    clock = Mock(return_value=100)
    monkeypatch.setattr("content.audio_visualiser.time", clock)
    visualiser.settings["rave_shuffle"].on_message("auto")
    visualiser.receive_track({"track": "a" * 64, "expires": 190})
    quiet = np.zeros(883)
    kick = quiet.copy()
    kick[3] = 1
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)

    clock.return_value = 191
    visualiser.receive_track({"track": "invalid", "expires": 290})
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 179)
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is Preset.PRINTWORKS

    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    show = visualiser.rave_preset
    assert show is not Preset.PRINTWORKS

    visualiser.receive_track({"track": "b" * 64, "expires": 290})
    visualiser._advance_scene(AudioStyle.RAVE, quiet, 25, 1)
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is show
    assert visualiser._rave.played == 0


def test_manual_choice_cancels_pending_change(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep a user-selected preset through a pending cue and missing metadata.

    Args:
        visualiser: Mixer with the track selector active.
        monkeypatch: Hold the MQTT expiry clock steady.
    """
    monkeypatch.setattr("content.audio_visualiser.time", Mock(return_value=100))
    visualiser.receive_track({"track": "a" * 64, "expires": 190})
    visualiser.settings["rave_shuffle"].on_message("track_change")
    visualiser.receive_track({"track": "b" * 64, "expires": 190})
    visualiser._advance_scene(AudioStyle.RAVE, np.zeros(883), 25, 0.01)

    visualiser.settings["rave_preset"].on_message("sub_zero")
    visualiser._advance_scene(AudioStyle.RAVE, np.zeros(883), 25, 2)
    kick = np.zeros(883)
    kick[3] = 1
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is Preset.SUB_ZERO

    visualiser.receive_track({"track": None, "expires": 190})
    visualiser._advance_scene(AudioStyle.RAVE, np.zeros(883), 25, 181)
    visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
    assert visualiser.rave_preset is Preset.SUB_ZERO


def test_shuffled_headliner_uses_auto_for_one_show(
    visualiser: AudioVisualiser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the next show's choreography when shuffle picks Headliner.

    Args:
        visualiser: Mixer using each named show's lighting.
        monkeypatch: Choose a deterministic sequence of shows.
    """
    shows = [PRESETS[Preset.HEADLINER], PRESETS[Preset.SUB_ZERO]]
    monkeypatch.setattr(
        "content.audio_scenes.rave.looks.choice",
        Mock(side_effect=shows),
    )
    visualiser.settings["rave_shuffle"].on_message("timed")
    kick = np.zeros(883)
    kick[3] = 1

    for show in shows:
        visualiser._advance_scene(AudioStyle.RAVE, np.zeros(883), 25, 181)
        visualiser._advance_scene(AudioStyle.RAVE, kick, 25, 0.01)
        assert visualiser._look() == show


def test_automatic_follows_energy() -> None:
    """Escalate lighting on a musical phrase and settle to a quiet rig in silence."""
    rave = Rave(PRESETS[Preset.HEADLINER])
    loud = AudioMotion(beat=3, bass=1, mids=0.95, treble=0.92)
    rave.advance(loud, 2, kick=True, shuffle=ShuffleMode.OFF, track=None)
    rigs = [rave.automatic]
    loud.beat += 1
    rave.advance(loud, 0.01, kick=True, shuffle=ShuffleMode.OFF, track=None)
    rigs.append(rave.automatic)
    rave.advance(AudioMotion(), 3, kick=False, shuffle=ShuffleMode.OFF, track=None)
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


def test_festival_controls(visualiser: AudioVisualiser) -> None:
    """Recall outdoor shows and recombine the stage with the indoor lighting.

    Args:
        visualiser: Mixer receiving the discovered MQTT commands.
    """
    settings = visualiser.settings
    motion = AudioMotion(kick=1, bass=0.8, lift=0.5)
    settings["rave_preset"].on_message("golden_hour")
    sunset = render_rave(motion, visualiser._rave)
    assert sunset[23, 10, 0] > 240
    assert sunset[23, 10, 1] > 220

    motion.flow += 0.75
    windy = render_rave(motion, visualiser._rave)
    assert np.any(windy[9:18, :11] != sunset[9:18, :11])

    settings["rave_preset"].on_message("after_dark")
    night = render_rave(motion, visualiser._rave)
    assert night[23, 10, 2] > night[23, 10, 0]
    assert visualiser.rave_stage is Stage.PYRAMID

    settings["rave_venue"].on_message("warehouse")
    indoors = render_rave(motion, visualiser._rave)
    assert visualiser.rave_preset is Preset.CUSTOM
    np.testing.assert_array_equal(indoors[26:31, 26:37], night[26:31, 26:37])
    assert np.any(indoors[:15] != night[:15])


def test_after_dark_fireworks() -> None:
    """Launch on a strong kick, let the sparks fall and respect the cooldown."""
    desk = Rave(PRESETS[Preset.AFTER_DARK])
    plain = Rave(desk.look)
    motion = AudioMotion(elapsed=3, kick=0.4, bass=0.6)
    desk.advance(motion, 0.01, kick=True, shuffle=ShuffleMode.OFF, track=None)
    np.testing.assert_array_equal(render_rave(motion, desk), render_rave(motion, plain))

    motion.elapsed = 4
    motion.kick = 1
    desk.advance(motion, 0.01, kick=True, shuffle=ShuffleMode.OFF, track=None)
    motion.elapsed += 0.3
    burst = render_rave(motion, desk)
    sky = render_rave(motion, plain)
    assert np.count_nonzero(burst[:20] != sky[:20]) > 100
    np.testing.assert_array_equal(burst[26:], sky[26:])

    motion.elapsed += 0.4
    assert np.any(render_rave(motion, desk)[:20] != burst[:20])

    motion.elapsed = 6
    desk.advance(motion, 0.01, kick=True, shuffle=ShuffleMode.OFF, track=None)
    np.testing.assert_array_equal(render_rave(motion, desk), sky)

    motion.elapsed = 13
    desk.advance(motion, 0.01, kick=True, shuffle=ShuffleMode.OFF, track=None)
    motion.elapsed += 0.3
    np.testing.assert_array_equal(render_rave(motion, desk), burst)


@pytest.mark.parametrize("stage", [Stage.LED_TOWERS, Stage.LED_WALL, Stage.BLINDER_BANKS])
def test_stage_separates_low_and_high_notes(stage: Stage) -> None:
    """Isolate the spectrum from the kick, moving lights and overall exposure.

    Args:
        stage: Fixtures responding to individual frequency bands.
    """
    look = PRESETS[Preset.SUB_ZERO]._replace(stage=stage, lighting=Lighting.BLACKOUT)
    rave = Rave(look, minimum=100)
    quiet = render_rave(AudioMotion(), rave)[:41, :, :3]

    highlights = []
    for hz in (75, 12000):
        motion = AudioMotion()
        magnitudes = np.zeros(883)
        magnitudes[hz // 25] = 1
        motion.advance(magnitudes, 25, 0.15)

        lit = render_rave(AudioMotion(bands=motion.bands), rave)[:41, :, :3]
        highlights.append(np.maximum(lit - quiet, 0))

    low, high = highlights
    if stage is Stage.LED_TOWERS:
        assert low[:, 20:44].mean() > high[:, 20:44].mean()
        assert high[:, :20].mean() > low[:, :20].mean()
        assert high[:, 44:].mean() > low[:, 44:].mean()
    else:
        assert low[:, :32].mean() > high[:, :32].mean()
        assert high[:, 32:].mean() > low[:, 32:].mean()


def test_blinders_cool_after_a_hit() -> None:
    """Let the bright lamp cores fade before the warm afterglow dies away."""
    look = PRESETS[Preset.FULL_BEAM]._replace(lighting=Lighting.BLACKOUT)
    rave = Rave(look, minimum=100)
    motion = AudioMotion()
    spectrum = np.zeros(883)
    spectrum[3] = 1
    brightness = []
    for dt in (0.04, 0.2, 0.8):
        motion.advance(spectrum, 25, dt)
        spectrum.fill(0)
        frame = render_rave(AudioMotion(bands=motion.bands), rave)
        brightness.append(frame[18:41, :20, :3].mean())

    hot, cooling, idle = brightness
    assert hot > cooling > idle


def test_crowd_silhouettes(visualiser: AudioVisualiser) -> None:
    """Hold the blackout rig at full flash and isolate each crowd's bounce.

    Args:
        visualiser: Mixer receiving crowd choices over MQTT.
    """
    visualiser.settings["rave_lighting"].on_message("blackout")
    silhouettes: set[bytes] = set()
    for crowd in Crowd:
        visualiser.settings["rave_crowd"].on_message(crowd.value)
        assert visualiser._rave.look.crowd is crowd

        still = render_rave(AudioMotion(kick=1), visualiser._rave)
        lifted = render_rave(AudioMotion(kick=1, lift=1), visualiser._rave)
        assert np.any(still[46:] != lifted[46:])
        silhouettes.add(lifted[20:].tobytes())

    assert len(silhouettes) == len(Crowd)


def test_composable_layers(visualiser: AudioVisualiser) -> None:
    """Each custom control changes the rendered scene without dropping the other layers.

    Args:
        visualiser: Mixer receiving individual edits.
    """
    motion = AudioMotion(kick=0.6, bass=0.8, mids=0.5, lift=0.25, treble=0.3)
    frame = render_rave(motion, visualiser._rave)
    for part, value in (
        ("crowd", Crowd.FESTIVAL_FLAGS),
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
    assert visualiser._rave.look.crowd is Crowd.FESTIVAL_FLAGS
