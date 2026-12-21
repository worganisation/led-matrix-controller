"""Discovery publishes current state while preserving retained command values."""

from __future__ import annotations

from json import dumps, loads
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock, patch

import pytest
from content import Clock, Combination, RainingGrid
from content.audio_visualiser import AudioVisualiser
from content.base import StopType
from content.current_print import CurrentPrint
from content.dynamic_content import DynamicContent
from content.setting import (
    FrequencySetting,
    ParameterSetting,
    TransitionableFrequencySetting,
    TransitionableParameterSetting,
)
from content.snake import TOPIC, Snake
from main import get_library
from models.matrix import Matrix
from paho.mqtt.client import MQTTMessage
from utils.const import AUDIO_MAX_MAGNITUDE_TOPIC
from utils.helpers import AudioStyle
from utils.mqtt import MqttClient
from utils.mqtt_discovery import discovery_config, register_discovery

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture
def mqtt_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[MqttClient]:
    """Use the actual callback dispatch with a disconnected Paho client."""
    MqttClient._instances.clear()
    with (
        patch("utils.mqtt.mqtt.Client"),
        patch.dict("content.base._CONTENT_STORE", clear=True),
    ):
        client = MqttClient()
        for cls in (
            FrequencySetting,
            ParameterSetting,
            TransitionableFrequencySetting,
            TransitionableParameterSetting,
        ):
            monkeypatch.setattr(cls, "_MQTT_CLIENT", client, raising=False)
        yield client

    MqttClient._instances.clear()


def test_discovery_lifecycle_does_not_overwrite_state(mqtt_client: MqttClient) -> None:
    """Verify that reconnects and HA births republish configs and current state.

    Args:
        mqtt_client: Controller connected to a mocked broker.
    """
    paho = cast("Mock", mqtt_client._client)
    contents = tuple(item for item in get_library() if isinstance(item, DynamicContent))
    register_discovery(mqtt_client, contents)
    assert not paho.publish.called

    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=True), None)
    assert not paho.publish.called

    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    first_configs = paho.publish.call_args_list.copy()
    configs = {
        call.args[0]: loads(call.args[1])
        for call in first_configs
        if call.args[0].endswith("/config")
    }
    expected_states = {
        payload["state_topic"]
        for topic, payload in configs.items()
        if topic.split("/")[1] in {"number", "select", "switch", "text", "sensor"}
    }
    assert {call.args[0] for call in first_configs} == configs.keys() | expected_states
    assert len(first_configs) == len(configs) + len(expected_states)
    assert all(
        call.kwargs["retain"] and call.kwargs["qos"] == 1 for call in first_configs
    )

    callback = paho.message_callback_add.call_args.args[1]
    paho.reset_mock()
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    assert paho.publish.call_args_list == first_configs

    paho.reset_mock()
    message = MQTTMessage(topic=b"homeassistant/status")
    for payload in (b"offline", b"", b"unexpected"):
        message.payload = payload
        callback(paho, None, message)
    assert not paho.publish.called

    message.payload = b"online"
    callback(paho, None, message)
    assert paho.publish.call_args_list == first_configs


def test_snake_discovery_restores_commands_and_live_counts(
    mqtt_client: MqttClient,
) -> None:
    """Use discovered controls and recover the running board after an HA birth.

    Args:
        mqtt_client: Controller connected to a mocked broker.
    """
    game = Snake()
    paho = cast("Mock", mqtt_client._client)
    for setting in game.settings.values():
        setting.matrix = Mock()
        mqtt_client.add_topic_callback(setting.mqtt_topic, setting.on_message)

    register_discovery(mqtt_client, (game,))
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    configs = {
        payload["default_entity_id"]: payload
        for call in paho.publish.call_args_list
        if call.args[0].endswith("/config") and (payload := loads(call.args[1]))
    }
    controls = {
        "width_pixels": ("parameter/width-pixels", 3),
        "intelligence": ("parameter/intelligence", 100),
        "snake_speed": ("frequency/snake-speed", 1),
        "food_generation_freq": ("frequency/food-generation-freq", 200),
        "turn_chance": ("parameter/turn-chance", 0),
        "turn_cooldown": ("parameter/turn-cooldown", 8),
    }
    counters = {"snake_length": 4, "food_count": 1, "high_score": 1}
    selector = configs["select.mtrxpi_snake_score_scope"]
    assert selector["options"] == ["Session", "All Time"]
    callbacks = dict(call.args for call in paho.message_callback_add.call_args_list)
    record = MQTTMessage(topic=f"{TOPIC}/parameter/all-time-best".encode())
    record.payload = b"73"
    record.retain = True
    callbacks[record.topic](paho, None, record)
    scope = MQTTMessage(topic=selector["command_topic"].encode())
    scope.payload = b'"all_time"'
    scope.retain = True
    callbacks[scope.topic](paho, None, scope)
    assert game.high_score == 73
    scope.payload = b'"session"'
    callbacks[scope.topic](paho, None, scope)

    for slug, (suffix, value) in controls.items():
        config = configs[f"number.mtrxpi_snake_{slug}"]
        topic = config["command_topic"]
        assert topic == f"{TOPIC}/{suffix}"
        message = MQTTMessage(topic=topic.encode())
        message.payload = dumps(value).encode()
        message.retain = True
        callbacks[topic](paho, None, message)

    frames = iter(game)
    for _ in range(4):
        next(frames)
        game.get_content()

    paho.reset_mock()
    birth = MQTTMessage(topic=b"homeassistant/status")
    birth.payload = b"online"
    callbacks["homeassistant/status"](paho, None, birth)
    published = {call.args[0]: call.args[1] for call in paho.publish.call_args_list}
    for slug, (_, value) in controls.items():
        config = configs[f"number.mtrxpi_snake_{slug}"]
        assert loads(published[config["state_topic"]]) == value

    for slug, count in counters.items():
        config = configs[f"sensor.mtrxpi_snake_{slug}"]
        assert config["unique_id"] == f"mtrxpi_snake_{slug}"
        assert published[config["state_topic"]] == count


def test_discovery_preserves_control_contracts(mqtt_client: MqttClient) -> None:
    """Check control IDs, bounds, enum choices and JSON command encoding.

    Args:
        mqtt_client: Disconnected client with recorded Paho calls.
    """
    contents = tuple(item for item in get_library() if isinstance(item, DynamicContent))
    register_discovery(mqtt_client, contents)
    mqtt_client._on_connect(
        mqtt_client._client,
        None,
        Mock(),
        Mock(is_failure=False),
        None,
    )
    paho = cast("Mock", mqtt_client._client)
    configs = {
        payload["unique_id"]: payload
        for call in paho.publish.call_args_list
        if call.args[0].endswith("/config") and (payload := loads(call.args[1]))
    }

    for content in contents:
        for setting in content.settings.values():
            if config := discovery_config(setting):
                topic, payload = config
                assert (
                    payload["unique_id"]
                    == f"mtrxpi_{content.id.replace('-', '_')}_{setting.slug}"
                )
                assert (
                    payload["default_entity_id"]
                    == f"{topic.split('/')[1]}.{payload['unique_id']}"
                )
                assert payload["command_topic"] == setting.mqtt_topic
                assert payload["state_topic"] == f"{setting.mqtt_topic}/state"

    assert (
        configs["mtrxpi_current_print_colour"]["rgb_command_topic"]
        == "prusa/preview/colour/set"
    )
    size = configs["mtrxpi_current_print_size"]
    assert (size["min"], size["max"], size["unit_of_measurement"]) == (10, 100, "%")
    view = configs["mtrxpi_current_print_view"]
    assert view["default_entity_id"] == "select.mtrxpi_current_print_view"
    assert view["options"] == ["Live Print Bed", "Spinning Model"]
    assert view["retain"]
    rate = configs["mtrxpi_current_print_frame_rate"]
    assert (rate["min"], rate["max"], rate["step"], rate["unit_of_measurement"]) == (
        1,
        60,
        1,
        "fps",
    )
    rain = configs["mtrxpi_raining_grid_rain_chance"]
    assert (rain["min"], rain["max"], rain["step"], rain["mode"]) == (
        0,
        100,
        0.001,
        "box",
    )
    sorter = configs["mtrxpi_sorter_algorithm"]
    assert "Bubblesort" in sorter["options"]
    assert sorter["command_template"] == "{{ slugify(value) | tojson }}"
    style = configs["mtrxpi_audio_visualiser_style"]
    assert style["default_entity_id"] == "select.mtrxpi_audio_visualiser_style"
    assert style["options"] == [
        "Spectrum",
        "Bass Jelly",
        "Dancing Penguins",
        "Dancing Aliens",
        "Dancing Skeleton",
        "Alien Abduction",
        "Disco Toast",
        "The Watcher",
        "Neon Drive",
        "London Drive",
        "Prism Bloom",
        "Godzilla vs Kong",
        "Rave",
    ]
    switch = configs["mtrxpi_sorter_randomize_algorithm"]
    assert switch["payload_on"] == switch["state_on"] == "true"
    assert switch["payload_off"] == switch["state_off"] == "false"
    text = configs["mtrxpi_audio_visualiser_low_magnitude_hex_color"]
    assert text["command_template"] == "{{ value | tojson }}"
    assert text["value_template"] == "{{ value_json }}"
    assert "mtrxpi_combination_content" not in configs
    assert "mtrxpi_now_playing_track_metadata" not in configs


def test_plant_switch_round_trip(mqtt_client: MqttClient) -> None:
    """Replay a retained plant switch command and report its state to Home Assistant.

    Args:
        mqtt_client: Disconnected client using real MQTT callback dispatch.
    """
    rain = RainingGrid()
    setting = rain.settings["plants_enabled"]
    setting.matrix = Mock()
    setting.subscribe(mqtt_client)
    paho = cast("Mock", mqtt_client._client)
    callback = paho.message_callback_add.call_args.args[1]

    register_discovery(mqtt_client, [rain])
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    switch_id = "mtrxpi_raining_grid_plants_enabled"
    config = next(
        loads(call.args[1])
        for call in paho.publish.call_args_list
        if call.args[0] == f"homeassistant/switch/{switch_id}/config"
    )
    assert config["default_entity_id"] == f"switch.{switch_id}"
    assert config["retain"]
    assert rain.plants_enabled

    message = MQTTMessage(topic=config["command_topic"].encode())
    message.retain = True
    for command, enabled in (("payload_off", False), ("payload_on", True)):
        message.payload = config[command].encode()
        callback(paho, None, message)
        assert rain.plants_enabled is enabled
        assert paho.publish.call_args.args == (config["state_topic"], dumps(enabled))
        assert paho.publish.call_args.kwargs["retain"]


def test_audio_style_commands_round_trip(mqtt_client: MqttClient) -> None:
    """Replay the MQTT commands for the discovered styles and verify their states.

    Args:
        mqtt_client: Controller connected to a mocked broker.
    """
    visualiser = AudioVisualiser()
    setting = visualiser.settings["style"]
    setting.matrix = Mock()
    mqtt_client.add_topic_callback(setting.mqtt_topic, setting.on_message)
    paho = cast("Mock", mqtt_client._client)
    callback = paho.message_callback_add.call_args.args[1]
    register_discovery(mqtt_client, [visualiser])
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    config = next(
        loads(call.args[1])
        for call in paho.publish.call_args_list
        if call.args[0] == "homeassistant/select/mtrxpi_audio_visualiser_style/config"
    )

    message = MQTTMessage(topic=config["command_topic"].encode())
    message.retain = True
    for label in reversed(config["options"]):
        command = label.lower().replace(" ", "_")
        message.payload = dumps(command).encode()
        callback(paho, None, message)
        assert visualiser.style.value == command
        state = paho.publish.call_args
        assert state.args == (config["state_topic"], dumps(command))
        assert state.kwargs["retain"] is True


def test_rave_shuffle_button(mqtt_client: MqttClient) -> None:
    """Accept live button presses while Rave is visible alone or behind the clock.

    Args:
        mqtt_client: Disconnected client with real MQTT callback dispatch.
    """
    paho = cast("Mock", mqtt_client._client)
    with patch("models.matrix.mtrx.RGBMatrix"):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    visualiser = AudioVisualiser(style=AudioStyle.RAVE, priority=20)
    clock = Clock(priority=15)
    combination = Combination(content=(visualiser, clock), priority=15)
    matrix.register_content(visualiser, clock, combination)
    register_discovery(mqtt_client, [visualiser])
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)

    button_id = "mtrxpi_audio_visualiser_rave_shuffle_now"
    button = next(
        loads(call.args[1])
        for call in paho.publish.call_args_list
        if call.args[0] == f"homeassistant/button/{button_id}/config"
    )
    assert button["default_entity_id"] == f"button.{button_id}"
    assert button["retain"] is False

    press = next(
        call.args[1]
        for call in paho.message_callback_add.call_args_list
        if call.args[0] == button["command_topic"]
    )
    message = MQTTMessage(topic=button["command_topic"].encode())
    message.payload = button["payload_press"].encode()

    def check_ignored() -> None:
        """Keep both the live mix and the broker's saved settings intact."""
        previous = visualiser._rave.look
        paho.publish.reset_mock()
        press(paho, None, message)
        assert visualiser._rave.look == previous
        paho.publish.assert_not_called()

    check_ignored()
    matrix.current_content = visualiser
    message.retain = True
    check_ignored()

    message.retain = False
    message.payload = b"1"
    check_ignored()

    message.payload = button["payload_press"].encode()
    visualiser.style = AudioStyle.SPECTRUM
    check_ignored()

    visualiser.style = AudioStyle.RAVE
    for current in (visualiser, combination):
        current.active = True
        matrix.current_content = current
        previous = visualiser.rave_preset
        paho.publish.reset_mock()
        press(paho, None, message)

        assert visualiser.rave_preset is not previous
        assert visualiser.rave_preset is visualiser._rave.look.preset
        paho.publish.assert_any_call(
            visualiser.settings["rave_preset"].state_topic,
            dumps(visualiser.rave_preset),
            qos=1,
            retain=True,
            properties=None,
        )

    combination.stop(StopType.PRIORITY, reset_priority=False)
    assert visualiser.active
    check_ignored()
    matrix.current_content = clock
    check_ignored()
    matrix.current_content = None


def test_retained_commands_restore_scaled_state_without_feedback(
    mqtt_client: MqttClient,
) -> None:
    """Apply a saved percentage exactly once and report the effective value.

    Args:
        mqtt_client: Controller connected to a mocked broker.
    """
    contents = tuple(item for item in get_library() if isinstance(item, DynamicContent))
    rain = next(item for item in contents if item.id == "raining-grid")
    setting = rain.settings["rain_chance"]
    setting.matrix = Mock()
    mqtt_client.add_topic_callback(setting.mqtt_topic, setting.on_message)
    paho = cast("Mock", mqtt_client._client)
    callback = paho.message_callback_add.call_args.args[1]
    register_discovery(mqtt_client, contents)
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    initial_states = {
        call.args[0]: loads(call.args[1])
        for call in paho.publish.call_args_list
        if call.args[0].endswith("/state")
    }
    assert initial_states.keys() == {
        control.state_topic
        for content in contents
        for control in content.settings.values()
        if control.state_topic
    }
    assert initial_states[setting.state_topic] == 25
    assert initial_states[rain.settings["plant_growth_chance"].state_topic] == 1
    assert initial_states[
        rain.settings["leaf_growth_chance"].state_topic
    ] == pytest.approx(0.5)
    assert (
        initial_states[rain.settings["plant_decay_propagation_speed"].state_topic] == 10
    )

    decay = rain.settings["plant_decay_propagation_speed"]
    decay.matrix = Mock()
    decay.on_message(20)
    assert decay.state_value == pytest.approx(20)
    assert paho.publish.call_args.args == (decay.state_topic, "20.0")

    paho.reset_mock()
    retained_command = MQTTMessage(topic=setting.mqtt_topic.encode())
    retained_command.payload = b"2.8"
    retained_command.retain = True
    callback(paho, None, retained_command)
    assert setting.value == pytest.approx(0.0028)
    assert paho.publish.call_args.args == (setting.state_topic, "2.8")
    callback(paho, None, retained_command)
    assert setting.value == pytest.approx(0.0028)
    assert all(
        call.args == (setting.state_topic, "2.8") for call in paho.publish.call_args_list
    )

    paho.reset_mock()
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    current_states = {
        call.args[0]: loads(call.args[1])
        for call in paho.publish.call_args_list
        if call.args[0].endswith("/state")
    }
    assert current_states[setting.state_topic] == pytest.approx(2.8)


def test_print_view_command(mqtt_client: MqttClient) -> None:
    """Restore a saved view and report only valid selections to Home Assistant.

    Args:
        mqtt_client: Disconnected client with real MQTT callback dispatch.
    """
    preview = CurrentPrint()
    setting = preview.settings["view"]
    setting.matrix = Mock()
    register_discovery(mqtt_client, [preview])
    mqtt_client.add_topic_callback(setting.mqtt_topic, setting.on_message)
    paho = cast("Mock", mqtt_client._client)
    callback = paho.message_callback_add.call_args.args[1]
    message = MQTTMessage(topic=setting.mqtt_topic.encode())
    message.retain = True
    assert setting.value == "live_print_bed"

    message.payload = b'"spinning_model"'
    callback(paho, None, message)
    assert setting.value == "spinning_model"
    assert paho.publish.call_args.args == (setting.state_topic, '"spinning_model"')

    message.payload = b'"unknown"'
    callback(paho, None, message)
    assert setting.value == "spinning_model"

    message.payload = b'"live_print_bed"'
    callback(paho, None, message)
    assert setting.value == "live_print_bed"
    assert paho.publish.call_args.args == (setting.state_topic, '"live_print_bed"')


def test_print_frame_rate_command(mqtt_client: MqttClient) -> None:
    """Restore a retained FPS command and keep its value on invalid updates.

    Args:
        mqtt_client: Disconnected client with real MQTT callback dispatch.
    """
    preview = next(item for item in get_library() if item.id == "current-print")
    assert isinstance(preview, DynamicContent)
    setting = preview.settings["frame_rate"]
    setting.matrix = Mock()
    register_discovery(mqtt_client, [preview])
    mqtt_client.add_topic_callback(setting.mqtt_topic, setting.on_message)
    paho = cast("Mock", mqtt_client._client)
    callback = paho.message_callback_add.call_args.args[1]
    message = MQTTMessage(topic=setting.mqtt_topic.encode())
    message.retain = True
    message.payload = b"24"
    callback(paho, None, message)
    assert setting.value == 24
    assert paho.publish.call_args.args == (setting.state_topic, "24")

    for invalid in (b"0", b"61", b"false", b"true", b"4.5"):
        message.payload = invalid
        callback(paho, None, message)
        assert setting.value == 24


def test_programmatic_updates_publish_current_state(mqtt_client: MqttClient) -> None:
    """Internal setting changes update HA and retain an externally scaled command."""
    contents = tuple(item for item in get_library() if isinstance(item, DynamicContent))
    register_discovery(mqtt_client, contents)
    rain = next(item for item in contents if item.id == "raining-grid")
    setting = rain.settings["plant_growth_chance"]
    rain.update_setting("plant_growth_chance", 0.025)
    paho = cast("Mock", mqtt_client._client)
    assert [
        (call.args[0], loads(call.args[1])) for call in paho.publish.call_args_list
    ] == [(setting.mqtt_topic, 2.5), (setting.state_topic, 2.5)]


def test_matrix_discovery_restores_brightness_and_queue(mqtt_client: MqttClient) -> None:
    """Restore a retained brightness command and refresh a populated screen on HA birth.

    Args:
        mqtt_client: Controller connected to a mocked broker.
    """
    paho = cast("Mock", mqtt_client._client)
    with patch("models.matrix.mtrx.RGBMatrix"):
        matrix = Matrix(mqtt_client=mqtt_client, content_works_with={})

    game = Snake()
    clock = Clock(priority=7)
    matrix.register_content(game, clock)
    register_discovery(mqtt_client, (matrix, game, clock))
    callbacks = dict(call.args for call in paho.message_callback_add.call_args_list)
    mqtt_client._on_connect(paho, None, Mock(), Mock(is_failure=False), None)
    configs = {
        payload["default_entity_id"]: payload
        for call in paho.publish.call_args_list
        if call.args[0].endswith("/config") and (payload := loads(call.args[1]))
    }
    brightness = configs["number.mtrxpi_matrix_brightness"]
    assert (brightness["min"], brightness["max"], brightness["step"]) == (1, 100, 1)
    command = brightness["command_topic"]
    assert command == matrix.mqtt_topic("parameter/brightness")
    message = MQTTMessage(topic=command.encode())
    message.payload = b"29"
    message.retain = True
    callbacks[command](paho, None, message)
    assert matrix.matrix.brightness == matrix.brightness == 29

    matrix.current_content = game
    matrix._content_queue.add(clock, {"source": "test"})
    paho.reset_mock()
    birth = MQTTMessage(topic=b"homeassistant/status")
    birth.payload = b"online"
    callbacks["homeassistant/status"](paho, None, birth)
    retained = {
        call.args[0]: call.args[1]
        for call in paho.publish.call_args_list
        if call.kwargs["retain"]
    }
    assert retained[f"{command}/state"] == "29"
    assert brightness["state_topic"] == f"{command}/state"
    assert command not in retained

    current = configs["sensor.mtrxpi_current_content"]
    assert retained[current["state_topic"]] == "snake"
    assert loads(retained[current["json_attributes_topic"]])["id"] == "snake"
    queue = configs["sensor.mtrxpi_content_queue"]
    assert retained[queue["state_topic"]] == 1
    assert loads(retained[queue["json_attributes_topic"]]) == {
        "7.000": {"id": "clock", "parameters": {"source": "test"}},
    }

    audio = configs["sensor.mtrxpi_audio_processor_max_magnitude"]
    assert audio["state_topic"] == AUDIO_MAX_MAGNITUDE_TOPIC
    assert AUDIO_MAX_MAGNITUDE_TOPIC not in retained

    matrix.clear_matrix()
    published = {call.args[0]: call.args[1] for call in paho.publish.call_args_list}
    assert published[current["state_topic"]] is None
    assert loads(published[current["json_attributes_topic"]]) == {}
