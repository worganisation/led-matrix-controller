"""Expose the content settings through Home Assistant MQTT discovery."""

from __future__ import annotations

from enum import StrEnum
from json import dumps
from typing import TYPE_CHECKING

from content.current_print import COLOUR_TOPIC, CurrentPrint
from content.setting import TransitionableSettingMixin
from print_preview.protocol import IMAGE_TOPIC

from .helpers import AudioStyle

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from content.dynamic_content import DynamicContent
    from content.setting import S, Setting

    from .mqtt import MqttClient


def _title(value: str) -> str:
    return value.replace("-", " ").replace("_", " ").title()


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
    elif setting.type_ is AudioStyle:
        domain = "select"
        labels = {style.value: _title(style) for style in AudioStyle}
        labels[AudioStyle.KAIJU_CLASH.value] = "Godzilla vs Kong"
        commands = {label: command for command, label in labels.items()}
        payload.update(
            options=list(labels.values()),
            command_template="{{ " + dumps(commands) + "[value] | tojson }}",
            value_template="{{ " + dumps(labels) + "[value_json] }}",
        )
    elif issubclass(setting.type_, StrEnum):
        domain = "select"
        payload.update(
            options=[_title(option) for option in setting.type_],
            command_template="{{ slugify(value) | tojson }}",
            value_template="{{ value_json.replace('_', ' ').title() }}",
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
        device={"identifiers": ["mtrxpi"], "name": "MtrxPi"},
        command_topic=setting.mqtt_topic,
        state_topic=f"{setting.mqtt_topic}/state",
        icon=setting.icon,
        retain=setting.retain_command,
    )

    return f"homeassistant/{domain}/{unique_id}/config", payload


def register_discovery(
    mqtt_client: MqttClient,
    contents: Iterable[DynamicContent],
) -> None:
    """Publish retained discovery on broker connections and Home Assistant births.

    Args:
        mqtt_client: Controller broker connection.
        contents: Registered content whose controls should be published.
    """
    configs: list[tuple[str, str]] = []
    state_publishers: list[Callable[[], None]] = []
    for content in contents:
        if isinstance(content, CurrentPrint):
            configs.extend((
                (
                    "homeassistant/image/mtrxpi_current_print/config",
                    dumps({
                        "name": "Current Print",
                        "unique_id": "mtrxpi_current_print_image",
                        "default_entity_id": "image.mtrxpi_current_print",
                        "device": {"identifiers": ["mtrxpi"], "name": "MtrxPi"},
                        "image_topic": IMAGE_TOPIC,
                        "content_type": "image/gif",
                    }),
                ),
                (
                    "homeassistant/light/mtrxpi_current_print_colour/config",
                    dumps({
                        "name": "Prusa Preview Colour",
                        "unique_id": "mtrxpi_current_print_colour",
                        "device": {"identifiers": ["mtrxpi"], "name": "MtrxPi"},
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

    def publish_configs() -> None:
        for topic, payload in configs:
            mqtt_client.publish(topic, payload, qos=1, retain=True)

        for publish_state in state_publishers:
            publish_state()

    def on_home_assistant_status(status: str | None) -> None:
        if status == "online":
            publish_configs()

    mqtt_client.add_connect_callback(publish_configs)
    mqtt_client.add_text_topic_callback("homeassistant/status", on_home_assistant_status)
