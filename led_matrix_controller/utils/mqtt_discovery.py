"""Expose the matrix settings and sensors through Home Assistant MQTT discovery."""

from __future__ import annotations

from enum import StrEnum
from json import dumps
from typing import TYPE_CHECKING

from content.audio_visualiser import AudioVisualiser
from content.combination import Combination
from content.current_print import COLOUR_TOPIC, CurrentPrint
from content.setting import TransitionableSettingMixin
from content.snake import Snake, counter_topic
from models.matrix import Matrix
from print_preview.protocol import IMAGE_TOPIC

from .const import AUDIO_MAX_MAGNITUDE_TOPIC, HOSTNAME

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from content.dynamic_content import DynamicContent
    from content.setting import S, Setting

    from .mqtt import MqttClient

_DEVICE = {"identifiers": ["mtrxpi"], "name": "MtrxPi"}


def _title(value: str) -> str:
    """Format a matrix identifier as a Home Assistant label.

    Args:
        value: Content ID, setting slug or option value.

    Returns:
        The display name with a lowercase "vs" between names.
    """
    return value.replace("-", " ").replace("_", " ").title().replace(" Vs ", " vs ")


def discovery_config(setting: Setting[S]) -> tuple[str, dict[str, object]] | None:
    """Describe a supported setting using its existing MQTT and entity identities.

    Args:
        setting: Controller setting to advertise.

    Returns:
        Discovery topic and configuration for controls managed by the controller.
    """
    payload: dict[str, object] = {}

    if setting.type_ in {int, float}:
        domain = "number"
        transition_rate = (
            setting.transition_rate
            if isinstance(setting, TransitionableSettingMixin)
            else 0.01
        )
        payload.update(
            min=setting.minimum,
            max=setting.maximum,
            mode=setting.display_mode,
            step=1 if setting.type_ is int else max(0.001, transition_rate),
            unit_of_measurement=setting.unit_of_measurement or " ",
        )
        if isinstance(setting.instance, Matrix) and setting.slug == "brightness":
            # The HA light uses 1-100%. Direct MQTT clients can also request zero.
            payload["min"] = 1
    elif issubclass(setting.type_, StrEnum):
        domain = "select"
        payload.update(
            options=[_title(option) for option in setting.type_],
            command_template="{{ slugify(value) | tojson }}",
            value_template=(
                "{{ value_json.replace('_', ' ').title().replace(' Vs ', ' vs ') }}"
            ),
        )
    elif setting.type_ is bool:
        domain = "switch"
        payload.update(
            payload_on="true",
            payload_off="false",
            state_on="true",
            state_off="false",
        )
    elif setting.type_ is str:
        domain = "text"
        payload.update(
            command_template="{{ value | tojson }}",
            value_template="{{ value_json }}",
        )
    else:
        return None

    unique_id = f"mtrxpi_{setting.instance.id.replace('-', '_')}_{setting.slug}"
    payload.update(
        name=f"{_title(setting.instance.id)}: {_title(setting.slug)}",
        unique_id=unique_id,
        default_entity_id=f"{domain}.{unique_id}",
        device=_DEVICE,
        command_topic=setting.mqtt_topic,
        state_topic=f"{setting.mqtt_topic}/state",
        icon=setting.icon,
        retain=setting.retain_command,
    )

    return f"homeassistant/{domain}/{unique_id}/config", payload


def _sensor_config(
    slug: str,
    name: str,
    state_topic: str,
    icon: str,
    **properties: object,
) -> tuple[str, str]:
    """Describe a read-only MQTT sensor on the MtrxPi device.

    Args:
        slug: Sensor ID without the device prefix.
        name: Display name within the device.
        state_topic: MQTT topic carrying the sensor value.
        icon: Material Design icon for Home Assistant.
        **properties: Sensor-specific attributes, units and measurement metadata.

    Returns:
        Retained discovery topic and encoded configuration.
    """
    unique_id = f"mtrxpi_{slug}"
    return f"homeassistant/sensor/{unique_id}/config", dumps({
        "name": name,
        "unique_id": unique_id,
        "default_entity_id": f"sensor.{unique_id}",
        "device": _DEVICE,
        "state_topic": state_topic,
        "icon": icon,
        "force_update": True,
        **properties,
    })


def _matrix_sensors(matrix: Matrix) -> list[tuple[str, str]]:
    """Connect the display and audio sensors to their existing MQTT publishers.

    Args:
        matrix: Display controller that owns the current content and queue topics.

    Returns:
        Discovery messages for the active content, queue and audio level.
    """
    return [
        _sensor_config(
            "current_content",
            "Current Content",
            matrix.current_content_topic,
            "mdi:animation-play-outline",
            json_attributes_topic=f"{matrix.current_content_topic}/attributes",
        ),
        _sensor_config(
            "content_queue",
            "Content Queue",
            f"{matrix.content_queue_topic}/state",
            "mdi:plus-box-multiple",
            json_attributes_topic=f"{matrix.content_queue_topic}/attributes",
            json_attributes_template="{{ { 'queue': value_json } | tojson }}",
            unit_of_measurement="items",
        ),
        _sensor_config(
            "audio_processor_max_magnitude",
            "Audio Processor: Max Magnitude",
            AUDIO_MAX_MAGNITUDE_TOPIC,
            "mdi:volume-vibrate",
            state_class="measurement",
            unit_of_measurement=" ",
        ),
    ]


def _rave_button(client: MqttClient, audio: AudioVisualiser) -> tuple[str, str]:
    """Subscribe to live shuffle presses and describe the button to Home Assistant.

    Args:
        client: Controller connection used for commands.
        audio: Visualiser registered with the matrix.

    Returns:
        Discovery topic and encoded button configuration.
    """
    topic = f"/{HOSTNAME}/{audio.id}/rave-shuffle-now"
    unique_id = "mtrxpi_audio_visualiser_rave_shuffle_now"

    def press(payload: object) -> None:
        """Ignore presses when an interruption leaves a child marked active.

        Args:
            payload: Decoded JSON command, true for a press.
        """
        current = audio.settings["rave_preset"].matrix.current_content
        if payload is not True or current is None or not current.active:
            return

        if current is audio or (
            isinstance(current, Combination)
            and any(child is audio for child in current.content)
        ):
            audio.shuffle_rave_now()

    client.add_topic_callback(topic, press, retained_callback=lambda _: None)
    return f"homeassistant/button/{unique_id}/config", dumps({
        "name": "Audio Visualiser: Rave Shuffle Now",
        "unique_id": unique_id,
        "default_entity_id": f"button.{unique_id}",
        "device": _DEVICE,
        "icon": "mdi:shuffle-variant",
        "command_topic": topic,
        "payload_press": "true",
        "retain": False,
    })


def register_discovery(
    mqtt_client: MqttClient,
    contents: Iterable[Matrix | DynamicContent],
) -> None:
    """Publish retained discovery on broker connections and Home Assistant births.

    Args:
        mqtt_client: Controller broker connection.
        contents: Matrix and registered content whose entities should be published.
    """
    configs: list[tuple[str, str]] = []
    state_publishers: list[Callable[[], None]] = []
    for content in contents:
        if isinstance(content, Matrix):
            configs.extend(_matrix_sensors(content))
            state_publishers.append(content.publish_content_state)

        if isinstance(content, AudioVisualiser):
            configs.append(_rave_button(mqtt_client, content))

        if isinstance(content, Snake):
            content.mqtt_client = mqtt_client
            mqtt_client.add_topic_callback(
                counter_topic("all_time_best"),
                content.restore_record,
                qos=1,
            )
            state_publishers.append(content.publish_counts)

            for slug, icon, unit in (
                ("snake_length", "mdi:snake", "cells"),
                ("food_count", "mdi:food", "bits"),
                ("high_score", "mdi:trophy", "bits"),
            ):
                configs.append(
                    _sensor_config(
                        f"snake_{slug}",
                        f"Snake: {_title(slug)}",
                        counter_topic(slug),
                        icon,
                        state_class="measurement",
                        unit_of_measurement=unit,
                    ),
                )

        if isinstance(content, CurrentPrint):
            configs.extend((
                (
                    "homeassistant/image/mtrxpi_current_print/config",
                    dumps({
                        "name": "Current Print",
                        "unique_id": "mtrxpi_current_print_image",
                        "default_entity_id": "image.mtrxpi_current_print",
                        "device": _DEVICE,
                        "image_topic": IMAGE_TOPIC,
                        "content_type": "image/gif",
                    }),
                ),
                (
                    "homeassistant/light/mtrxpi_current_print_colour/config",
                    dumps({
                        "name": "Prusa Preview Colour",
                        "unique_id": "mtrxpi_current_print_colour",
                        "device": _DEVICE,
                        "command_topic": f"{COLOUR_TOPIC}/power/set",
                        "state_topic": f"{COLOUR_TOPIC}/power/state",
                        "rgb_command_topic": f"{COLOUR_TOPIC}/set",
                        "rgb_state_topic": f"{COLOUR_TOPIC}/rgb/state",
                    }),
                ),
            ))

        for setting in content.settings.values():
            if config := discovery_config(setting):
                topic, payload = config
                configs.append((topic, dumps(payload)))
                setting.state_topic = f"{setting.mqtt_topic}/state"
                state_publishers.append(setting.publish_state)

    _register_discovery_callbacks(mqtt_client, configs, state_publishers)


def _register_discovery_callbacks(
    mqtt_client: MqttClient,
    configs: list[tuple[str, str]],
    state_publishers: list[Callable[[], None]],
) -> None:
    """Restore discovery and state on broker connections and Home Assistant births.

    Args:
        mqtt_client: Controller broker connection.
        configs: Discovery topics and their encoded payloads.
        state_publishers: Callbacks that read and publish current values.
    """

    def publish_configs() -> None:
        """Announce all entities before publishing their current values."""
        for topic, payload in configs:
            mqtt_client.publish(topic, payload, qos=1, retain=True)

        for publish_state in state_publishers:
            publish_state()

    def on_home_assistant_status(status: str | None) -> None:
        """Restore entities when Home Assistant comes online.

        Args:
            status: Home Assistant's MQTT availability message.
        """
        if status == "online":
            publish_configs()

    mqtt_client.add_connect_callback(publish_configs)
    mqtt_client.add_text_topic_callback("homeassistant/status", on_home_assistant_status)
