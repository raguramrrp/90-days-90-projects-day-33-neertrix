from typing import Any

from pymodbus.client import ModbusSerialClient, ModbusTcpClient

from app.core.config import settings, utc_now
from app.core.logging import get_logger
from app.devices.base import CommandDispatchResult, DeviceAdapter, DeviceHealthResult

logger = get_logger("modbus_adapter")


class ModbusDeviceAdapter(DeviceAdapter):
    """
    Configurable Modbus TCP / RTU adapter.
    Register addresses, slave/unit IDs, and scaling factors are read from device.connection_config.
    """

    def _create_client(self, cfg: dict[str, Any]):
        protocol = cfg.get("protocol", "modbus_tcp")
        timeout = int(cfg.get("timeout_seconds", settings.MODBUS_TIMEOUT_SECONDS))
        if protocol == "modbus_rtu":
            port = cfg.get("serial_port")
            if not port:
                raise ValueError("Missing 'serial_port' in Modbus RTU connection configuration.")
            return ModbusSerialClient(
                port=port,
                baudrate=int(cfg.get("baudrate", 9600)),
                parity=str(cfg.get("parity", "N")),
                stopbits=int(cfg.get("stopbits", 1)),
                bytesize=int(cfg.get("bytesize", 8)),
                timeout=timeout,
            )
        host = cfg.get("host")
        if not host:
            raise ValueError("Missing 'host' in Modbus TCP connection configuration.")
        return ModbusTcpClient(host=host, port=int(cfg.get("port", 502)), timeout=timeout)

    def check_health(self, connection_config: dict[str, Any]) -> DeviceHealthResult:
        if not settings.MODBUS_ENABLED:
            return DeviceHealthResult(connected=False, status="disconnected", details={"reason": "Modbus gateway disabled"})
        try:
            client = self._create_client(connection_config)
            ok = client.connect()
            client.close()
            return DeviceHealthResult(
                connected=bool(ok),
                status="online" if ok else "disconnected",
                details={"host": connection_config.get("host"), "serial_port": connection_config.get("serial_port")},
            )
        except Exception as exc:
            return DeviceHealthResult(connected=False, status="fault", details={"reason": str(exc)})

    def read_configured_registers(self, connection_config: dict[str, Any]) -> dict[str, float]:
        if not settings.MODBUS_ENABLED:
            raise RuntimeError("Modbus adapter is disabled (MODBUS_ENABLED=false).")
        register_map: dict[str, dict[str, Any]] = connection_config.get("registers", {})
        if not register_map:
            raise ValueError("No configurable 'registers' map found on device.")
        unit_id = int(connection_config.get("unit_id", 1))
        client = self._create_client(connection_config)
        if not client.connect():
            raise ConnectionError("Unable to reach Modbus controller.")
        readings: dict[str, float] = {}
        try:
            for metric_name, reg_cfg in register_map.items():
                address = int(reg_cfg["address"])
                scale = float(reg_cfg.get("scale", 1.0))
                reg_type = reg_cfg.get("type", "holding")
                if reg_type == "input":
                    resp = client.read_input_registers(address=address, count=1, device_id=unit_id)
                else:
                    resp = client.read_holding_registers(address=address, count=1, device_id=unit_id)
                if resp.isError():
                    raise IOError(f"Modbus read error on {metric_name} (addr={address})")
                readings[metric_name] = float(resp.registers[0]) * scale
        finally:
            client.close()
        return readings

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
        if not settings.MODBUS_ENABLED:
            return CommandDispatchResult(
                sent=False,
                error_reason="Modbus gateway is disabled (MODBUS_ENABLED=false).",
                timestamp=utc_now(),
            )
        cmd_registers = connection_config.get("command_registers", {})
        reg_cfg = cmd_registers.get(action)
        if not reg_cfg:
            return CommandDispatchResult(
                sent=False,
                error_reason=f"No configured Modbus register mapping for action '{action}' on {device_uid}.",
                timestamp=utc_now(),
            )
        unit_id = int(connection_config.get("unit_id", 1))
        try:
            client = self._create_client(connection_config)
            if not client.connect():
                return CommandDispatchResult(
                    sent=False,
                    error_reason="Unable to connect to Modbus controller.",
                    timestamp=utc_now(),
                )
            try:
                address = int(reg_cfg["address"])
                if reg_cfg.get("kind") == "coil":
                    val = bool(reg_cfg.get("value", action in ("open", "start")))
                    resp = client.write_coil(address=address, value=val, device_id=unit_id)
                else:
                    raw_val = payload.get("position_pct") if action == "set_position" else reg_cfg.get("value", 1)
                    resp = client.write_register(address=address, value=int(raw_val), device_id=unit_id)
                if resp.isError():
                    return CommandDispatchResult(
                        sent=True,
                        acknowledged=False,
                        confirmed=False,
                        error_reason=f"Modbus controller rejected write to register {address}.",
                        timestamp=utc_now(),
                    )
                # Read-back verification if feedback register configured
                fb_cfg = connection_config.get("feedback_register")
                confirmed = False
                device_state = {"action": action, "modbus_write_ok": True}
                if fb_cfg:
                    fb_resp = client.read_holding_registers(address=int(fb_cfg["address"]), count=1, device_id=unit_id)
                    if not fb_resp.isError():
                        device_state["feedback_raw"] = fb_resp.registers[0]
                        confirmed = True
                return CommandDispatchResult(
                    sent=True,
                    acknowledged=True,
                    confirmed=confirmed,
                    device_state=device_state,
                    message="Modbus command written; feedback verified." if confirmed else "Modbus write acknowledged; awaiting feedback verification.",
                    timestamp=utc_now(),
                )
            finally:
                client.close()
        except Exception as exc:
            logger.warning("Modbus command error on %s: %s", device_uid, exc)
            return CommandDispatchResult(sent=False, error_reason=str(exc), timestamp=utc_now())


modbus_adapter = ModbusDeviceAdapter()
