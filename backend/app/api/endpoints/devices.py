from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.tank_motor import ingest_tank_reading
from app.core.config import to_ist, utc_now
from app.database.session import get_db
from app.devices.modbus_adapter import modbus_adapter
from app.devices.mqtt_gateway import mqtt_gateway
from app.models.auth import User
from app.models.infrastructure import Device, Pipeline, Sensor, Tank
from app.models.telemetry import Measurement
from app.schemas.common import DeviceCreateRequest, TelemetryIngestRequest
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_alert_and_notify

router = APIRouter(prefix="/devices", tags=["Devices & Telemetry"])


def _sanitize_connection_config(cfg: dict) -> dict:
    """Never expose credentials or secrets in API responses."""
    blocked_keys = {"password", "secret", "token", "api_key", "private_key"}
    return {k: ("***" if k.lower() in blocked_keys else v) for k, v in (cfg or {}).items()}


@router.get("")
def list_devices(_: User = Depends(require_permissions("devices.read")), db: Session = Depends(get_db)):
    devices = db.scalars(select(Device).order_by(Device.id)).all()
    return [
        {
            "id": d.id,
            "device_uid": d.device_uid,
            "name": d.name,
            "category": d.category,
            "protocol": d.protocol,
            "assigned_asset_type": d.assigned_asset_type,
            "assigned_asset_id": d.assigned_asset_id,
            "zone_id": d.zone_id,
            "latitude": d.latitude,
            "longitude": d.longitude,
            "connection_config": _sanitize_connection_config(d.connection_config),
            "health_status": d.health_status,
            "firmware_version": d.firmware_version,
            "last_communication_ist": to_ist(d.last_communication_at).isoformat() if d.last_communication_at else None,
            "last_reading_summary": d.last_reading_summary,
            "is_active": d.is_active,
        }
        for d in devices
    ]


@router.post("", status_code=201)
def register_device(
    payload: DeviceCreateRequest,
    current_user: User = Depends(require_permissions("devices.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Device).where(Device.device_uid == payload.device_uid)):
        raise HTTPException(status_code=409, detail="Device UID already registered.")

    dev = Device(
        **payload.model_dump(),
        health_status="online" if payload.protocol == "plc_gateway" else "disconnected",
    )
    db.add(dev)
    db.flush()
    record_audit_log(
        db, user=current_user, category="device_event", action="register_device",
        asset_type="device", asset_id=dev.id, asset_label=dev.device_uid,
        requested_state={"category": dev.category, "protocol": dev.protocol}, outcome="confirmed",
    )
    db.commit()
    return {"id": dev.id, "device_uid": dev.device_uid}


@router.delete("/{device_id}")
def delete_device(
    device_id: int,
    current_user: User = Depends(require_permissions("devices.manage")),
    db: Session = Depends(get_db),
):
    dev = db.get(Device, device_id)
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found.")
    uid = dev.device_uid
    db.delete(dev)
    record_audit_log(
        db, user=current_user, category="device_event", action="remove_device",
        asset_type="device", asset_id=device_id, asset_label=uid, outcome="confirmed",
    )
    db.commit()
    return {"deleted": True}


@router.get("/gateway/status")
def gateway_status(_: User = Depends(require_permissions("devices.read")), db: Session = Depends(get_db)):
    online_count = len(db.scalars(select(Device).where(Device.health_status == "online", Device.is_active.is_(True))).all())
    return {
        "online_controllers": online_count,
        "mqtt": mqtt_gateway.status_summary,
        "modbus": {
            "enabled": modbus_adapter.check_health({}).details.get("reason") != "Modbus gateway disabled",
        },
    }


@router.post("/telemetry/ingest")
def ingest_telemetry(
    payload: TelemetryIngestRequest,
    _: User = Depends(require_permissions("devices.manage")),
    db: Session = Depends(get_db),
):
    now = payload.recorded_at or utc_now()
    if payload.tank_code:
        tank = db.scalar(select(Tank).where(Tank.tank_code == payload.tank_code))
        if not tank:
            raise HTTPException(status_code=404, detail="Tank not found.")
        return ingest_tank_reading(
            db,
            tank=tank,
            level_pct=payload.value,
            inlet_flow_lpm=payload.inlet_flow_lpm,
            outlet_flow_lpm=payload.outlet_flow_lpm,
        )

    if payload.sensor_code:
        sensor = db.scalar(select(Sensor).where(Sensor.sensor_code == payload.sensor_code))
        if not sensor:
            raise HTTPException(status_code=404, detail="Sensor not found.")
        quality = "valid"
        if sensor.min_valid_value is not None and payload.value < sensor.min_valid_value:
            quality = "out_of_range"
        if sensor.max_valid_value is not None and payload.value > sensor.max_valid_value:
            quality = "out_of_range"

        sensor.latest_value = payload.value
        sensor.health_status = "online"
        sensor.last_reading_at = now
        if sensor.device_id:
            dev = db.get(Device, sensor.device_id)
            if dev:
                dev.health_status = "online"
                dev.last_communication_at = now
                dev.last_reading_summary = f"{payload.value} {sensor.unit}"

        m = Measurement(
            sensor_id=sensor.id,
            zone_id=sensor.zone_id,
            pipeline_id=sensor.pipeline_id,
            metric_type=sensor.sensor_type if sensor.sensor_type in ("flow", "pressure", "velocity") else payload.metric_type,
            value=payload.value,
            unit=sensor.unit,
            quality_flag=quality,
            recorded_at=now,
        )
        db.add(m)

        if sensor.pipeline_id and sensor.sensor_type == "pressure":
            pipe = db.get(Pipeline, sensor.pipeline_id)
            if pipe and (payload.value < pipe.min_pressure_bar or payload.value > pipe.max_pressure_bar):
                pipe.operational_status = "attention"
                create_alert_and_notify(
                    db,
                    category="abnormal_pressure",
                    severity="high",
                    title=f"Pressure threshold breach on {pipe.name}",
                    description=f"Measured {payload.value:.2f} bar (expected {pipe.min_pressure_bar:.2f}-{pipe.max_pressure_bar:.2f} bar).",
                    asset_type="pipeline",
                    asset_id=pipe.id,
                    asset_label=pipe.name,
                    zone_id=pipe.zone_id,
                    supporting_measurements={"pressure_bar": payload.value},
                )

        db.commit()
        return {"ingested": True, "measurement_id": m.id, "quality_flag": quality}

    raise HTTPException(status_code=400, detail="Provide either sensor_code or tank_code.")
