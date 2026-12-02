import json
from typing import Any, Optional

import paho.mqtt.client as mqtt

from app.core.config import settings, utc_now
from app.core.logging import get_logger
from app.devices.base import CommandDispatchResult, DeviceAdapter, DeviceHealthResult

logger = get_logger("mqtt_gateway")


class MQTTDeviceGateway(DeviceAdapter):
    """
    Modular MQTT telemetry ingestion and command channel.
    Remains cleanly disconnected when MQTT_ENABLED=false or broker is unreachable.
    """

    def __init__(self) -> None:
        self._client: Optional[mqtt.Client] = None
        self._connected: bool = False
        self._last_error: Optional[str] = None

    @property
    def is_connected(self) -> bool:
        return bool(settings.MQTT_ENABLED and self._connected)

    @property
    def status_summary(self) -> dict[str, Any]:
        return {
            "enabled": settings.MQTT_ENABLED,
            "connected": self.is_connected,
            "broker_host": settings.MQTT_BROKER_HOST if settings.MQTT_ENABLED else None,
            "broker_port": settings.MQTT_BROKER_PORT if settings.MQTT_ENABLED else None,
            "tls_enabled": settings.MQTT_TLS_ENABLED,
            "last_error": self._last_error,
        }

    def start(self, on_message_callback=None) -> bool:
        if not settings.MQTT_ENABLED:
            self._connected = False
            logger.info("MQTT gateway disabled by configuration (MQTT_ENABLED=false).")
            return False
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="neertrix-backend-gateway")
            if settings.MQTT_USERNAME:
                client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)
            if settings.MQTT_TLS_ENABLED:
                client.tls_set()

            def _on_connect(cl, _userdata, _flags, reason_code, _properties=None):
                if reason_code == 0:
                    self._connected = True
                    self._last_error = None
                    cl.subscribe(settings.MQTT_TELEMETRY_TOPIC, qos=1)
                    cl.subscribe(settings.MQTT_ACK_TOPIC, qos=1)
                    logger.info("Connected to MQTT broker at %s:%s", settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT)
                else:
                    self._connected = False
                    self._last_error = f"Broker rejected connection (code {reason_code})"

            def _on_disconnect(_cl, _userdata, _flags, reason_code, _properties=None):
                self._connected = False
                if reason_code != 0:
                    self._last_error = f"Disconnected unexpectedly (code {reason_code})"

            def _on_message(_cl, _userdata, msg):
                if on_message_callback:
                    try:
                        payload = json.loads(msg.payload.decode("utf-8"))
                        on_message_callback(msg.topic, payload)
                    except Exception as exc:
                        logger.warning("Rejected malformed MQTT message on %s: %s", msg.topic, exc)

            client.on_connect = _on_connect
            client.on_disconnect = _on_disconnect
            client.on_message = _on_message
            client.connect_async(settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT, keepalive=60)
            client.loop_start()
            self._client = client
            return True
        except Exception as exc:
            self._connected = False
            self._last_error = str(exc)
            logger.warning("MQTT startup failed cleanly: %s", exc)
            return False

    def stop(self) -> None:
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
        self._connected = False

    def check_health(self, connection_config: dict[str, Any]) -> DeviceHealthResult:
        if not settings.MQTT_ENABLED:
            return DeviceHealthResult(connected=False, status="disconnected", details={"reason": "MQTT gateway disabled"})
        if not self.is_connected:
            return DeviceHealthResult(connected=False, status="disconnected", details={"reason": self._last_error or "Broker offline"})
        return DeviceHealthResult(connected=True, status="online", details={"topic": connection_config.get("topic")})

    def dispatch_command(
        self,
        *,
        command_uid: str,
        device_uid: str,
        target_type: str,
        action: str,
        payload: dict[str, Any],
        connection_config: dict[str, Any],
    ) -> CommandDispatchResult:
        if not settings.MQTT_ENABLED or not self.is_connected or self._client is None:
            return CommandDispatchResult(
                sent=False,
                acknowledged=False,
                confirmed=False,
                error_reason="MQTT broker is not connected; physical command cannot be transmitted.",
                timestamp=utc_now(),
            )
        topic = connection_config.get("command_topic") or f"{settings.MQTT_COMMAND_TOPIC_PREFIX}/{device_uid}"
        body = json.dumps(
            {
                "command_uid": command_uid,
                "device_uid": device_uid,
                "target_type": target_type,
                "action": action,
                "payload": payload,
                "sent_at": utc_now().isoformat(),
            }
        )
        info = self._client.publish(topic, body, qos=1)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            return CommandDispatchResult(
                sent=False,
                error_reason=f"MQTT publish failed (rc={info.rc}).",
                timestamp=utc_now(),
            )
        # Physical confirmation arrives asynchronously via ack channel, NEVER assumed immediately!
        return CommandDispatchResult(
            sent=True,
            acknowledged=False,
            confirmed=False,
            message=f"Command published to {topic}; awaiting hardware acknowledgement.",
            timestamp=utc_now(),
        )


mqtt_gateway = MQTTDeviceGateway()
