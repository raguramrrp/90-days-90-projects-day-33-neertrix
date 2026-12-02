# NEERTRIX — Device Integration & Hardware Guide

## Supported Protocols

1. **MQTT Telemetry & Command Channel (`backend/app/devices/mqtt_gateway.py`)**
   - Subscribe telemetry topic (configurable): `neertrix/+/telemetry/#`
   - Subscribe acknowledgement topic: `neertrix/+/ack/#`
   - Command publish topic: `neertrix/commands/<device_uid>`
   - Authentication: username/password and optional TLS (`MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_TLS_ENABLED`).

   **Expected Telemetry JSON Payload:**
   ```json
   {
     "sensor_code": "PS-SN-01",
     "metric_type": "pressure",
     "value": 2.45,
     "recorded_at": "2026-12-02T14:00:00+00:00"
   }
   ```

   **Expected Command Acknowledgement JSON Payload (or `POST /api/v1/commands/{command_uid}/acknowledge`):**
   ```json
   {
     "device_uid": "VLV-CTRL-04",
     "ack_state": "confirmed",
     "confirmed_feedback": { "state": "open", "position_pct": 100.0 },
     "message": "Limit switch open confirmed"
   }
   ```

2. **Modbus TCP / RTU (`backend/app/devices/modbus_adapter.py`)**
   - Register addresses, coil mappings, slave `unit_id`, and scaling factors are stored per-device in `device.connection_config` (never hardcoded).
   - Example `connection_config`:
   ```json
   {
     "protocol": "modbus_tcp",
     "host": "192.168.10.45",
     "port": 502,
     "unit_id": 1,
     "registers": {
       "pressure_bar": { "address": 40001, "type": "holding", "scale": 0.01 }
     },
     "command_registers": {
       "open": { "kind": "coil", "address": 1, "value": true },
       "close": { "kind": "coil", "address": 1, "value": false }
     },
     "feedback_register": { "address": 40005 }
   }
   ```

## Hardware Requirements (Field Deployment)

- Industrial PLC / RTU or LoRaWAN-to-MQTT gateway with hardware interlocks (dry-run float switch, thermal overload relay, mechanical limit switches on motorised valves).
- Pressure transmitters (4–20 mA / RS-485 Modbus), electromagnetic/ultrasonic flow meters, and ultrasonic tank-level sensors.
- NEERTRIX software safeguards complement—and **never replace**—physical electrical relays and mechanical relief valves.
