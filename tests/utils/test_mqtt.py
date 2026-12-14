"""Tests for MQTT client reconnection behaviour."""

from __future__ import annotations

from unittest.mock import Mock, patch

import pytest
from paho.mqtt.client import MQTTMessage
from utils.mqtt import MqttClient


@pytest.fixture(autouse=True)
def reset_mqtt_client_singleton() -> None:
    """Prevent MQTT client state leaking between tests."""
    MqttClient._instances.clear()


@patch("utils.mqtt.mqtt.Client")
def test_restores_topic_subscriptions_on_connect(mock_client_cls: Mock) -> None:
    """Restore delivery rules and distinguish saved part commands from live edits.

    Args:
        mock_client_cls: Paho transport recording each subscription and callback.
    """
    paho_client = mock_client_cls.return_value
    mqtt_client = MqttClient()
    callback = Mock()
    replay = Mock()
    part = "/mtrxpi/audio-visualiser/parameter/rave-palette"
    mqtt_client.add_topic_callback("/mtrxpi/matrix/queue-content", callback)
    mqtt_client.add_topic_callback("/mtrxpi/matrix/brightness", callback)
    mqtt_client.add_topic_callback("/mtrxpi/current-print/state", callback, qos=1)
    mqtt_client.add_topic_callback(
        part,
        callback,
        no_local=True,
        retained_callback=replay,
    )
    dispatch = paho_client.message_callback_add.call_args.args[1]

    for reconnect in (False, True):
        if reconnect:
            paho_client.subscribe.reset_mock()
            mqtt_client._on_connect(
                paho_client,
                None,
                Mock(),
                Mock(is_failure=False),
                None,
            )

        options = {
            call.args[0]: call.kwargs["options"]
            for call in paho_client.subscribe.call_args_list
        }
        assert {topic: (opt.QoS, opt.noLocal) for topic, opt in options.items()} == {
            "/mtrxpi/matrix/queue-content": (0, False),
            "/mtrxpi/matrix/brightness": (0, False),
            "/mtrxpi/current-print/state": (1, False),
            part: (0, True),
        }

    message = MQTTMessage(topic=part.encode())
    message.retain = True
    message.payload = b'"inferno"'
    dispatch(paho_client, None, message)

    message.retain = False
    message.payload = b'"ultraviolet"'
    dispatch(paho_client, None, message)
    replay.assert_called_once_with("inferno")
    callback.assert_called_once_with("ultraviolet")


@patch("utils.mqtt.mqtt.Client")
def test_explicit_retain_false_overrides_default(mock_client_cls: Mock) -> None:
    """Transient messages stay transient when the client default is retained."""
    mqtt_client = MqttClient(retain=True)
    mqtt_client.publish("/mtrxpi/test", "payload", retain=False)

    assert mock_client_cls.return_value.publish.call_args.kwargs["retain"] is False
