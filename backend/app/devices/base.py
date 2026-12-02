from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class CommandDispatchResult:
    sent: bool
    acknowledged: bool = False
    confirmed: bool = False
    device_state: Optional[dict[str, Any]] = None
    message: str = ""
    error_reason: Optional[str] = None
    timestamp: Optional[datetime] = None


@dataclass
class DeviceHealthResult:
    connected: bool
    status: str
    details: dict[str, Any] = field(default_factory=dict)


class DeviceAdapter(ABC):
    """Modular hardware adapter contract for MQTT, Modbus, and field PLC gateways."""

    @abstractmethod
    def check_health(self, connection_config: dict[str, Any]) -> DeviceHealthResult:
        """Check whether the target device/gateway is reachable."""

    @abstractmethod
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
        """Send a hardware command to the device gateway."""
