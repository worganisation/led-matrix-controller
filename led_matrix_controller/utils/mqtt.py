"""Module for holding the main controller function(s) for controlling the GUI."""

from __future__ import annotations

import sys
from json import JSONDecodeError, loads
from typing import TYPE_CHECKING, Any, ClassVar, TypeVar

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
from paho.mqtt.subscribeoptions import SubscribeOptions
from utils import const
from wg_utilities.loggers import get_streaming_logger

if TYPE_CHECKING:
    from collections.abc import Callable

    from paho.mqtt.properties import Properties
    from paho.mqtt.reasoncodes import ReasonCode

LOGGER = get_streaming_logger(__name__)


class Singleton(type):
    """Singleton metaclass."""

    _instances: ClassVar[dict[type[Any], Any]] = {}

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """Return the instance if it already exists, otherwise create it."""
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)

        return cls._instances[cls]


T = TypeVar("T", bound=object)


class MqttClient(metaclass=Singleton):
    """MQTT Client wrapper class."""

    CONNECTION_RETRY_LIMIT: ClassVar[int] = 3

    def __init__(
        self,
        *,
        connect: bool = False,
        userdata: Any = None,
        retain: bool = False,
    ) -> None:
        self._client = mqtt.Client(
            callback_api_version=CallbackAPIVersion.VERSION2,
            userdata=userdata,
            protocol=mqtt.MQTTv5,
        )
        self._client.username_pw_set(
            username=const.MQTT_USERNAME,
            password=const.MQTT_PASSWORD,
        )
        self._client.on_connect = self._on_connect
        self._client.on_connect_fail = self._on_connect_fail
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message
        self._client.on_subscribe = self._on_subscribe

        self._retain = retain
        self._topics: dict[str, SubscribeOptions] = {}
        self._connect_callbacks: list[Callable[[], None]] = []

        self._connection_failures = 0

        if connect and not self._client.is_connected():
            LOGGER.debug(
                "Connecting to MQTT broker at %s. This device's hostname is %s",
                const.MQTT_HOST,
                const.HOSTNAME,
            )
            self._client.connect(const.MQTT_HOST)

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: object,
        flags: mqtt.ConnectFlags,
        rc: ReasonCode,
        properties: Properties | None,
    ) -> None:
        """Restore subscriptions and announce state after a broker connection.

        Args:
            client: Connected Paho client.
            userdata: Application data supplied to Paho.
            flags: Session flags from the broker.
            rc: Connection result.
            properties: MQTT connection properties.
        """
        _ = userdata, flags, properties
        LOGGER.info("Connected with result code: %s", rc)
        self._connection_failures = 0

        # A broker restart clears its in-memory subscription state. Keep track of
        # callbacks registered by this process and restore their subscriptions on
        # every successful connection.
        if rc.is_failure:
            return

        for topic, options in tuple(self._topics.items()):
            client.subscribe(topic, options=options)

        if self._topics:
            LOGGER.info("Restored %d MQTT subscriptions", len(self._topics))

        for callback in tuple(self._connect_callbacks):
            callback()

    def add_connect_callback(self, callback: Callable[[], None]) -> None:
        """Run a callback after subscriptions are restored on each successful connection."""
        self._connect_callbacks.append(callback)

    def _on_connect_fail(
        self,
        client: mqtt.Client,
        userdata: Any,
    ) -> None:
        _ = client, userdata
        LOGGER.error("Failed to connect to MQTT broker")
        self._connection_failures += 1

        if self._connection_failures >= self.CONNECTION_RETRY_LIMIT:
            msg = f"Failed to connect to MQTT broker after {self.CONNECTION_RETRY_LIMIT} attempts. Exiting."
            LOGGER.error(msg)
            sys.exit(msg)

    def _on_disconnect(  # ruff:ignore[no-self-use]
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: mqtt.DisconnectFlags,
        rc: ReasonCode,
        properties: Properties | None,
    ) -> None:
        _ = client, userdata, flags, properties
        LOGGER.info("Disconnected with reason code: %s", rc)

    def _on_message(  # ruff:ignore[no-self-use]
        self,
        client: mqtt.Client,
        userdata: Any,
        message: mqtt.MQTTMessage,
    ) -> None:
        _ = client, userdata
        LOGGER.info("Received message: %s", message.payload)

    def _on_subscribe(  # ruff:ignore[no-self-use]
        self,
        client: mqtt.Client,
        userdata: Any,
        mid: int,
        rc: list[ReasonCode],
        properties: Properties,
    ) -> None:
        _ = client, userdata, rc, properties
        LOGGER.debug("Subscribed with message ID: %s", mid)

    def add_topic_callback(
        self,
        topic: str,
        callback: Callable[[T], None],
        *,
        qos: int = 0,
        no_local: bool = False,
        retained_callback: Callable[[T], None] | None = None,
    ) -> None:
        """Subscribe a callback to JSON messages.

        Args:
            topic: MQTT filter to subscribe.
            callback: Consumer of decoded JSON.
            qos: Requested subscription quality of service.
            no_local: Exclude this client's own publications.
            retained_callback: Handler for a saved value replayed on subscription.
        """

        def _cb(_: mqtt.Client, __: object, msg: mqtt.MQTTMessage) -> None:
            """Decode messages without logging signed URLs in their payloads.

            Args:
                _: MQTT client receiving the message.
                __: Unused client data.
                msg: Incoming JSON message.
            """
            LOGGER.debug(
                "Received%s message on topic %s (%d bytes)",
                " retained" if msg.retain else "",
                topic,
                len(msg.payload),
            )

            try:
                payload = loads(msg.payload)
            except JSONDecodeError:
                if not msg.payload:
                    LOGGER.debug("Message received to clear topic %s", msg.topic)
                    return

                LOGGER.exception("Failed to decode JSON on %s", msg.topic)
                return

            if msg.retain and retained_callback is not None:
                retained_callback(payload)
            else:
                callback(payload)

        self._register_topic_callback(topic, _cb, qos, no_local=no_local)

    def add_text_topic_callback(
        self,
        topic: str,
        callback: Callable[[str | None], None],
    ) -> None:
        """Subscribe to plain-text state, mapping a cleared retained value to None."""

        def _cb(_: mqtt.Client, __: object, msg: mqtt.MQTTMessage) -> None:
            try:
                payload = msg.payload.decode("utf-8")
            except UnicodeDecodeError:
                LOGGER.exception("Failed to decode text payload on %s", topic)
                return

            callback(payload or None)

        self._register_topic_callback(topic, _cb)

    def _register_topic_callback(
        self,
        topic: str,
        callback: Callable[[mqtt.Client, object, mqtt.MQTTMessage], None],
        qos: int = 0,
        *,
        no_local: bool = False,
    ) -> None:
        """Preserve delivery and echo options across broker connections.

        Args:
            topic: Broker topic filter.
            callback: Paho callback for matching publications.
            qos: Requested subscription quality of service.
            no_local: Exclude this client's own publications.
        """
        options = SubscribeOptions(qos=qos, noLocal=no_local)
        self._topics[topic] = options
        self._client.message_callback_add(topic, callback)
        self._client.subscribe(topic, options=options)
        LOGGER.info("Added callback `%s` for topic: %s", callback.__qualname__, topic)

    def loop_forever(self) -> None:
        """Start the MQTT loop."""
        LOGGER.info("Starting MQTT loop")

        try:
            self._client.loop_forever()
        except ValueError as err:
            if "Invalid host" in str(err):
                self._client.disconnect()
                self._client.host = const.MQTT_HOST
                self._client.loop_forever()
            else:
                raise

    def publish(
        self,
        topic: str,
        payload: mqtt.PayloadType,
        *,
        qos: int = 0,
        retain: bool | None = None,
        properties: Properties | None = None,
    ) -> None:
        """Publish a message to the MQTT broker.

        Args:
            topic: The topic to publish the message to
            payload: The message to publish
            qos: The quality of service to use
            retain: Whether to retain the message on the topic
            properties: The properties to include in the message
        """
        self._client.publish(
            topic,
            payload,
            qos=qos,
            retain=self._retain if retain is None else retain,
            properties=properties,
        )
        LOGGER.debug(
            "Published message to topic %s%s: %r",
            topic,
            " with retain flag set"
            if (self._retain if retain is None else retain)
            else "",
            payload,
        )
