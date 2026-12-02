from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.scheduling import build_upcoming_calendar
from app.automation.tank_motor import compute_tank_volume_liters, ingest_tank_reading, operate_pump
from app.core.config import to_ist, utc_now
from app.database.session import get_db
from app.devices.mqtt_gateway import mqtt_gateway
from app.models.auth import User
from app.models.commands import Command
from app.models.complaints import Complaint
from app.models.geography import Locality, Street, Zone
from app.models.household import HouseholdMeter
from app.models.infrastructure import Junction, Pipeline, Pump, Sensor, Tank, Valve
from app.models.intelligence import Anomaly
from app.models.telemetry import HouseholdReading, Measurement
from app.schemas.common import (
    JunctionCreateRequest,
    PipelineCreateRequest,
    PumpCreateRequest,
    PumpOperateRequest,
    SensorCreateRequest,
    TankCreateRequest,
    TankTelemetryRequest,
    TankUpdateRequest,
    ValveCreateRequest,
)
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Assets & Overview"])


@router.get("/overview")
def get_overview(
    locality_id: Optional[int] = None,
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    locality = db.get(Locality, locality_id) if locality_id else db.scalar(select(Locality).where(Locality.is_active.is_(True)))
    zones = db.scalars(select(Zone).where(Zone.is_active.is_(True))).all()
    tanks = db.scalars(select(Tank).where(Tank.is_active.is_(True))).all()
    pumps = db.scalars(select(Pump).where(Pump.is_active.is_(True))).all()
    junctions = db.scalars(select(Junction).where(Junction.is_active.is_(True))).all()
    streets = db.scalars(select(Street).where(Street.is_active.is_(True))).all()
    pipelines = db.scalars(select(Pipeline).where(Pipeline.is_active.is_(True))).all()
    valves = db.scalars(select(Valve).where(Valve.is_active.is_(True))).all()
    sensors = db.scalars(select(Sensor).where(Sensor.is_active.is_(True))).all()
    meters = db.scalars(select(HouseholdMeter).where(HouseholdMeter.is_active.is_(True))).all()

    total_capacity = sum(t.capacity_liters for t in tanks)
    tanks_with_level = [t for t in tanks if t.current_level_pct is not None]
    total_current_vol = sum((t.current_volume_liters or 0.0) for t in tanks_with_level)
    weighted_level_pct = round((total_current_vol / total_capacity) * 100.0, 1) if total_capacity > 0 and tanks_with_level else None

    flow_values = [t.inlet_flow_lpm for t in tanks if t.inlet_flow_lpm is not None]
    if not flow_values:
        flow_values = [s.latest_value for s in sensors if s.sensor_type == "flow" and s.latest_value is not None and s.health_status == "online"]
    inlet_flow_lpm = round(sum(flow_values), 1) if flow_values else None

    pressure_values = [s.latest_value for s in sensors if s.sensor_type == "pressure" and s.latest_value is not None and s.health_status == "online"]
    avg_pressure_bar = round(sum(pressure_values) / len(pressure_values), 2) if pressure_values else None

    connected_sensors = sum(1 for s in sensors if s.health_status == "online")
    operational_valves = sum(1 for v in valves if v.valve_type in ("motorised", "prv") and v.connectivity_status == "online" and v.fault_state == "none")
    active_zones = sum(1 for z in zones if z.operational_status == "active")

    open_complaints = db.scalars(
        select(Complaint).where(Complaint.status.in_(["received", "under_review", "assigned", "in_progress", "reopened"]))
    ).all()
    recent_anomalies = db.scalars(
        select(Anomaly).where(Anomaly.status.in_(["open", "investigating"])).order_by(Anomaly.detected_at.desc()).limit(5)
    ).all()
    pending_commands = db.scalars(
        select(Command).where(Command.state.in_(["pending", "sent", "acknowledged", "executing"])).order_by(Command.created_at.desc()).limit(10)
    ).all()

    # Household daily consumption summary (last 7 days aggregated)
    now = utc_now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = now - timedelta(days=7)
    recent_readings = db.scalars(select(HouseholdReading).where(HouseholdReading.recorded_at >= week_start)).all()
    today_readings = [r for r in recent_readings if r.recorded_at.replace(tzinfo=now.tzinfo) >= day_start]
    today_kl = round(sum(max(0.0, r.delta_liters) for r in today_readings) / 1000.0, 2) if today_readings else None

    daily_bars_map: dict[str, float] = {}
    for r in recent_readings:
        dk = to_ist(r.recorded_at).strftime("%d %b")
        daily_bars_map[dk] = daily_bars_map.get(dk, 0.0) + max(0.0, r.delta_liters) / 1000.0
    daily_bars = [{"day": k, "kl": round(v, 2)} for k, v in daily_bars_map.items()]

    # Connection status
    if connected_sensors > 0 or mqtt_gateway.is_connected:
        system_conn_status = "connected"
    else:
        system_conn_status = "disconnected"

    return {
        "timezone": "Asia/Kolkata",
        "server_time_ist": to_ist(now).isoformat(),
        "system_connection_status": system_conn_status,
        "locality": {
            "id": locality.id,
            "display_label": f"{locality.focus_area} - {locality.locality_name}",
            "breadcrumb": f"{locality.city} Corporation / {locality.locality_name} / {locality.focus_area}",
            "center_lat": locality.center_lat,
            "center_lng": locality.center_lng,
            "default_zoom": locality.default_zoom,
        } if locality else None,
        "metrics": {
            "registered_tanks": len(tanks),
            "tank_storage_capacity_liters": round(total_capacity, 1),
            "current_tank_level_pct": weighted_level_pct,
            "current_tank_volume_liters": round(total_current_vol, 1) if tanks_with_level else None,
            "incoming_water_flow_lpm": inlet_flow_lpm,
            "network_pressure_bar": avg_pressure_bar,
            "active_zones": active_zones,
            "total_zones": len(zones),
            "connected_sensors": connected_sensors,
            "total_sensors": len(sensors),
            "operational_motorised_valves": operational_valves,
            "total_motorised_valves": sum(1 for v in valves if v.valve_type in ("motorised", "prv")),
            "open_complaints": len(open_complaints),
        },
        "map_data": {
            "zones": [
                {
                    "id": z.id, "code": z.code, "name": z.name,
                    "boundary_geojson": z.boundary_geojson,
                    "center_lat": z.center_lat, "center_lng": z.center_lng,
                    "operational_status": z.operational_status,
                    "verification_status": z.verification_status,
                }
                for z in zones
            ],
            "tanks": [
                {
                    "id": t.id, "code": t.tank_code, "name": t.name,
                    "latitude": t.latitude, "longitude": t.longitude,
                    "capacity_liters": t.capacity_liters,
                    "current_level_pct": t.current_level_pct,
                    "sensor_status": t.sensor_status,
                }
                for t in tanks
            ],
            "pumps": [
                {
                    "id": p.id, "code": p.pump_code, "name": p.name,
                    "latitude": p.latitude, "longitude": p.longitude,
                    "confirmed_state": p.confirmed_state,
                    "connectivity_status": p.connectivity_status,
                    "fault_state": p.fault_state,
                }
                for p in pumps
            ],
            "pipelines": [
                {
                    "id": p.id, "code": p.segment_code, "name": p.name,
                    "zone_id": p.zone_id,
                    "pipeline_role": p.pipeline_role,
                    "coordinates_geojson": p.coordinates_geojson,
                    "operational_status": p.operational_status,
                    "expected_pressure_bar": p.expected_pressure_bar,
                }
                for p in pipelines
            ],
            "junctions": [
                {
                    "id": j.id, "code": j.junction_code, "name": j.name,
                    "zone_id": j.zone_id, "latitude": j.latitude, "longitude": j.longitude,
                }
                for j in junctions
            ],
            "streets_count": len(streets),
            "valves": [
                {
                    "id": v.id, "code": v.valve_code, "name": v.name,
                    "zone_id": v.zone_id,
                    "latitude": v.latitude, "longitude": v.longitude,
                    "valve_type": v.valve_type,
                    "confirmed_state": v.confirmed_state,
                    "confirmed_position_pct": v.confirmed_position_pct,
                    "supports_position_control": v.supports_position_control,
                    "upstream_pressure_bar": v.upstream_pressure_bar,
                    "downstream_pressure_bar": v.downstream_pressure_bar,
                    "connectivity_status": v.connectivity_status,
                    "fault_state": v.fault_state,
                    "last_operation_ist": to_ist(v.last_operation_at).isoformat() if v.last_operation_at else None,
                }
                for v in valves
            ],
            "sensors": [
                {
                    "id": s.id, "code": s.sensor_code, "name": s.name,
                    "sensor_type": s.sensor_type, "unit": s.unit,
                    "latitude": s.latitude, "longitude": s.longitude,
                    "latest_value": s.latest_value,
                    "health_status": s.health_status,
                }
                for s in sensors
            ],
            "household_meters_count": len(meters),
            "fault_markers": [
                {"id": a.id, "code": a.anomaly_code, "asset_label": a.asset_label, "severity": a.severity, "type": a.anomaly_type}
                for a in recent_anomalies
            ],
        },
        "panels": {
            "tank_summary": [
                {
                    "id": t.id, "code": t.tank_code, "name": t.name,
                    "level_pct": t.current_level_pct, "capacity_liters": t.capacity_liters,
                    "sensor_status": t.sensor_status,
                }
                for t in tanks
            ],
            "recent_anomalies": [
                {
                    "id": a.id, "code": a.anomaly_code, "type": a.anomaly_type,
                    "asset_label": a.asset_label, "severity": a.severity,
                    "detected_at_ist": to_ist(a.detected_at).isoformat(),
                    "explanation": a.explanation,
                }
                for a in recent_anomalies
            ],
            "upcoming_schedules": build_upcoming_calendar(db, days=3)[:5],
            "recent_complaints": [
                {
                    "id": c.id, "complaint_number": c.complaint_number,
                    "area_name": c.area_name, "category": c.category,
                    "status": c.status, "priority": c.priority,
                    "submitted_at_ist": to_ist(c.submitted_at).isoformat(),
                }
                for c in sorted(open_complaints, key=lambda x: x.submitted_at, reverse=True)[:5]
            ],
            "consumption_summary": {
                "today_kl": today_kl,
                "meters_registered": len(meters),
                "has_readings": len(today_readings) > 0,
                "daily_bars": daily_bars,
            },
            "pending_approvals": [
                {
                    "command_uid": c.command_uid, "target_type": c.target_type,
                    "action": c.action, "state": c.state,
                }
                for c in pending_commands
            ],
        },
    }


@router.get("/tanks")
def list_tanks(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    tanks = db.scalars(select(Tank).order_by(Tank.id)).all()
    pumps = db.scalars(select(Pump)).all()
    pumps_by_tank: dict[int, list] = {}
    for p in pumps:
        if p.tank_id:
            pumps_by_tank.setdefault(p.tank_id, []).append(
                {
                    "id": p.id, "pump_code": p.pump_code, "name": p.name,
                    "confirmed_state": p.confirmed_state, "connectivity_status": p.connectivity_status,
                    "fault_state": p.fault_state, "maintenance_lockout": p.maintenance_lockout,
                    "min_run_minutes": p.min_run_minutes, "max_run_minutes": p.max_run_minutes,
                    "restart_delay_seconds": p.restart_delay_seconds,
                }
            )
    return [
        {
            "id": t.id, "tank_code": t.tank_code, "name": t.name, "zone_id": t.zone_id,
            "latitude": t.latitude, "longitude": t.longitude,
            "capacity_liters": t.capacity_liters,
            "current_level_pct": t.current_level_pct,
            "current_volume_liters": t.current_volume_liters if t.current_volume_liters is not None else compute_tank_volume_liters(t.capacity_liters, t.current_level_pct),
            "min_operating_pct": t.min_operating_pct,
            "max_safe_pct": t.max_safe_pct,
            "low_level_threshold_pct": t.low_level_threshold_pct,
            "high_level_threshold_pct": t.high_level_threshold_pct,
            "auto_fill_start_pct": t.auto_fill_start_pct,
            "auto_fill_stop_pct": t.auto_fill_stop_pct,
            "auto_control_enabled": t.auto_control_enabled,
            "overflow_protection_enabled": t.overflow_protection_enabled,
            "inlet_flow_lpm": t.inlet_flow_lpm,
            "outlet_flow_lpm": t.outlet_flow_lpm,
            "sensor_status": t.sensor_status,
            "last_telemetry_ist": to_ist(t.last_telemetry_at).isoformat() if t.last_telemetry_at else None,
            "is_active": t.is_active,
            "pumps": pumps_by_tank.get(t.id, []),
        }
        for t in tanks
    ]


@router.post("/tanks", status_code=201)
def create_tank(
    payload: TankCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Tank).where(Tank.tank_code == payload.tank_code)):
        raise HTTPException(status_code=409, detail="Tank code already exists.")
    tank = Tank(**payload.model_dump())
    db.add(tank)
    db.flush()
    record_audit_log(
        db, user=current_user, category="asset_config", action="create_tank",
        asset_type="tank", asset_id=tank.id, asset_label=tank.name, outcome="confirmed",
    )
    db.commit()
    return {"id": tank.id, "tank_code": tank.tank_code}


@router.patch("/tanks/{tank_id}")
def update_tank(
    tank_id: int,
    payload: TankUpdateRequest,
    current_user: User = Depends(require_permissions("tank.automate")),
    db: Session = Depends(get_db),
):
    tank = db.get(Tank, tank_id)
    if not tank:
        raise HTTPException(status_code=404, detail="Tank not found.")
    prev = {"auto_fill_start_pct": tank.auto_fill_start_pct, "auto_fill_stop_pct": tank.auto_fill_stop_pct, "auto_control_enabled": tank.auto_control_enabled}
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(tank, k, v)
    record_audit_log(
        db, user=current_user, category="asset_config", action="update_tank_automation",
        asset_type="tank", asset_id=tank.id, asset_label=tank.name,
        previous_state=prev, requested_state=payload.model_dump(exclude_unset=True), outcome="confirmed",
    )
    db.commit()
    return {"id": tank.id, "updated": True}


@router.post("/tanks/{tank_id}/telemetry")
def push_tank_telemetry(
    tank_id: int,
    payload: TankTelemetryRequest,
    _: User = Depends(require_permissions("devices.manage")),
    db: Session = Depends(get_db),
):
    tank = db.get(Tank, tank_id)
    if not tank:
        raise HTTPException(status_code=404, detail="Tank not found.")
    return ingest_tank_reading(
        db,
        tank=tank,
        level_pct=payload.level_pct,
        inlet_flow_lpm=payload.inlet_flow_lpm,
        outlet_flow_lpm=payload.outlet_flow_lpm,
    )


@router.get("/pumps")
def list_pumps(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": p.id, "pump_code": p.pump_code, "name": p.name, "tank_id": p.tank_id, "zone_id": p.zone_id,
            "latitude": p.latitude, "longitude": p.longitude,
            "rated_power_kw": p.rated_power_kw, "max_flow_lpm": p.max_flow_lpm, "vfd_supported": p.vfd_supported,
            "confirmed_state": p.confirmed_state, "connectivity_status": p.connectivity_status,
            "fault_state": p.fault_state, "maintenance_lockout": p.maintenance_lockout,
            "min_run_minutes": p.min_run_minutes, "max_run_minutes": p.max_run_minutes,
            "restart_delay_seconds": p.restart_delay_seconds,
        }
        for p in db.scalars(select(Pump).order_by(Pump.id)).all()
    ]


@router.post("/pumps", status_code=201)
def create_pump(
    payload: PumpCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Pump).where(Pump.pump_code == payload.pump_code)):
        raise HTTPException(status_code=409, detail="Pump code already exists.")
    pump = Pump(**payload.model_dump())
    db.add(pump)
    db.flush()
    record_audit_log(
        db, user=current_user, category="asset_config", action="create_pump",
        asset_type="pump", asset_id=pump.id, asset_label=pump.name, outcome="confirmed",
    )
    db.commit()
    return {"id": pump.id, "pump_code": pump.pump_code}


@router.post("/pumps/{pump_id}/operate")
def operate_pump_endpoint(
    pump_id: int,
    payload: PumpOperateRequest,
    current_user: User = Depends(require_permissions("pump.operate")),
    db: Session = Depends(get_db),
):
    pump = db.get(Pump, pump_id)
    if not pump:
        raise HTTPException(status_code=404, detail="Pump not found.")
    res = operate_pump(
        db,
        pump=pump,
        action=payload.action,
        user=current_user,
        confirm=payload.confirm,
        idempotency_key=payload.idempotency_key,
    )
    cmd = res["command"]
    return {
        "preview": res["preview"],
        "action": res["action"],
        "safety_checks": res["safety_checks"],
        "command": {
            "command_uid": cmd.command_uid,
            "state": cmd.state,
            "failure_reason": cmd.failure_reason,
        } if cmd else None,
    }


@router.get("/junctions")
def list_junctions(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": j.id, "junction_code": j.junction_code, "name": j.name,
            "zone_id": j.zone_id, "junction_type": j.junction_type,
            "latitude": j.latitude, "longitude": j.longitude, "elevation_m": j.elevation_m,
        }
        for j in db.scalars(select(Junction).order_by(Junction.id)).all()
    ]


@router.post("/junctions", status_code=201)
def create_junction(
    payload: JunctionCreateRequest,
    _: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Junction).where(Junction.junction_code == payload.junction_code)):
        raise HTTPException(status_code=409, detail="Junction code already exists.")
    j = Junction(**payload.model_dump())
    db.add(j)
    db.commit()
    return {"id": j.id, "junction_code": j.junction_code}


@router.get("/valves")
def list_valves(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": v.id, "valve_code": v.valve_code, "name": v.name, "zone_id": v.zone_id,
            "junction_id": v.junction_id, "latitude": v.latitude, "longitude": v.longitude,
            "valve_type": v.valve_type, "supports_position_control": v.supports_position_control,
            "confirmed_state": v.confirmed_state, "desired_state": v.desired_state,
            "confirmed_position_pct": v.confirmed_position_pct,
            "upstream_pressure_bar": v.upstream_pressure_bar,
            "downstream_pressure_bar": v.downstream_pressure_bar,
            "connectivity_status": v.connectivity_status,
            "controller_feedback": v.controller_feedback,
            "fault_state": v.fault_state,
            "auto_operation_enabled": v.auto_operation_enabled,
            "maintenance_lockout": v.maintenance_lockout,
            "last_operation_ist": to_ist(v.last_operation_at).isoformat() if v.last_operation_at else None,
            "is_active": v.is_active,
        }
        for v in db.scalars(select(Valve).order_by(Valve.id)).all()
    ]


@router.post("/valves", status_code=201)
def create_valve(
    payload: ValveCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Valve).where(Valve.valve_code == payload.valve_code)):
        raise HTTPException(status_code=409, detail="Valve code already exists.")
    v = Valve(**payload.model_dump())
    db.add(v)
    db.flush()
    record_audit_log(
        db, user=current_user, category="asset_config", action="create_valve",
        asset_type="valve", asset_id=v.id, asset_label=v.name, outcome="confirmed",
    )
    db.commit()
    return {"id": v.id, "valve_code": v.valve_code}


@router.get("/pipelines")
def list_pipelines(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    pipes = db.scalars(select(Pipeline).order_by(Pipeline.id)).all()
    sensors = db.scalars(select(Sensor).where(Sensor.pipeline_id.is_not(None))).all()
    by_pipe: dict[int, list[Sensor]] = {}
    for s in sensors:
        if s.pipeline_id:
            by_pipe.setdefault(s.pipeline_id, []).append(s)

    result = []
    for p in pipes:
        ps = by_pipe.get(p.id, [])
        flow_vals = [s.latest_value for s in ps if s.sensor_type == "flow" and s.latest_value is not None]
        press_vals = [s.latest_value for s in ps if s.sensor_type == "pressure" and s.latest_value is not None]
        incoming_flow = flow_vals[0] if flow_vals else None
        outgoing_flow = flow_vals[-1] if len(flow_vals) > 1 else None
        pressure_avg = round(sum(press_vals) / len(press_vals), 2) if press_vals else None
        velocity_mps = None
        if incoming_flow is not None and p.diameter_mm > 0:
            area_m2 = 3.14159265 * ((p.diameter_mm / 1000.0) / 2.0) ** 2
            flow_m3s = (incoming_flow / 1000.0) / 60.0
            velocity_mps = round(flow_m3s / area_m2, 3)

        result.append(
            {
                "id": p.id, "segment_code": p.segment_code, "name": p.name, "zone_id": p.zone_id,
                "start_junction_id": p.start_junction_id, "end_junction_id": p.end_junction_id,
                "upstream_valve_id": p.upstream_valve_id, "downstream_valve_id": p.downstream_valve_id,
                "pipeline_role": p.pipeline_role, "length_meters": p.length_meters, "diameter_mm": p.diameter_mm,
                "material": p.material, "expected_pressure_bar": p.expected_pressure_bar,
                "min_pressure_bar": p.min_pressure_bar, "max_pressure_bar": p.max_pressure_bar,
                "max_flow_lpm": p.max_flow_lpm, "coordinates_geojson": p.coordinates_geojson,
                "operational_status": p.operational_status, "verification_status": p.verification_status,
                "incoming_flow_lpm": incoming_flow,
                "outgoing_flow_lpm": outgoing_flow,
                "estimated_loss_lpm": round(incoming_flow - outgoing_flow, 2) if (incoming_flow is not None and outgoing_flow is not None) else None,
                "current_pressure_bar": pressure_avg,
                "flow_velocity_mps": velocity_mps,
                "sensors": [{"id": s.id, "code": s.sensor_code, "type": s.sensor_type, "health": s.health_status, "value": s.latest_value} for s in ps],
            }
        )
    return result


@router.post("/pipelines", status_code=201)
def create_pipeline(
    payload: PipelineCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Pipeline).where(Pipeline.segment_code == payload.segment_code)):
        raise HTTPException(status_code=409, detail="Pipeline segment code already exists.")
    pipe = Pipeline(**payload.model_dump(), operational_status="normal")
    db.add(pipe)
    db.flush()
    record_audit_log(
        db, user=current_user, category="asset_config", action="create_pipeline",
        asset_type="pipeline", asset_id=pipe.id, asset_label=pipe.name, outcome="confirmed",
    )
    db.commit()
    return {"id": pipe.id, "segment_code": pipe.segment_code}


@router.get("/pipelines/{pipeline_id}/metrics")
def get_pipeline_metrics(
    pipeline_id: int,
    hours: int = 24,
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    pipe = db.get(Pipeline, pipeline_id)
    if not pipe:
        raise HTTPException(status_code=404, detail="Pipeline not found.")
    since = utc_now() - timedelta(hours=hours)
    rows = db.scalars(
        select(Measurement).where(Measurement.pipeline_id == pipeline_id, Measurement.recorded_at >= since).order_by(Measurement.recorded_at.asc())
    ).all()
    return {
        "pipeline_id": pipe.id,
        "segment_code": pipe.segment_code,
        "history": [
            {
                "recorded_at_ist": to_ist(r.recorded_at).isoformat(),
                "metric_type": r.metric_type,
                "value": r.value,
                "unit": r.unit,
                "quality_flag": r.quality_flag,
            }
            for r in rows
        ],
    }


@router.get("/sensors")
def list_sensors(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": s.id, "sensor_code": s.sensor_code, "name": s.name, "sensor_type": s.sensor_type,
            "unit": s.unit, "device_id": s.device_id, "zone_id": s.zone_id,
            "pipeline_id": s.pipeline_id, "tank_id": s.tank_id,
            "latitude": s.latitude, "longitude": s.longitude,
            "latest_value": s.latest_value, "health_status": s.health_status,
            "last_reading_ist": to_ist(s.last_reading_at).isoformat() if s.last_reading_at else None,
        }
        for s in db.scalars(select(Sensor).order_by(Sensor.id)).all()
    ]


@router.post("/sensors", status_code=201)
def create_sensor(
    payload: SensorCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Sensor).where(Sensor.sensor_code == payload.sensor_code)):
        raise HTTPException(status_code=409, detail="Sensor code already exists.")
    s = Sensor(**payload.model_dump())
    db.add(s)
    db.flush()
    record_audit_log(
        db, user=current_user, category="asset_config", action="create_sensor",
        asset_type="sensor", asset_id=s.id, asset_label=s.name, outcome="confirmed",
    )
    db.commit()
    return {"id": s.id, "sensor_code": s.sensor_code}
