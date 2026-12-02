from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import SafetyInterlockError
from app.devices.command_service import dispatch_asset_command
from app.models.auth import User
from app.models.geography import Zone
from app.models.infrastructure import Pipeline, Pump, Tank, Valve


def evaluate_valve_safety(
    db: Session,
    *,
    valve: Valve,
    action: str,
    position_pct: Optional[float] = None,
) -> dict[str, Any]:
    """
    Execute pre-operation safety checks required before operating a motorised valve:
    connectivity, registration, pressure/flow telemetry, tank/pump health, downstream limits,
    zone isolation risk, and alternate route availability.
    """
    blocking_reasons: list[str] = []
    warnings: list[str] = []

    is_motorised = valve.valve_type in ("motorised", "prv")
    is_controllable = is_motorised and valve.is_active and not valve.maintenance_lockout
    device_connected = valve.connectivity_status == "online"

    if not is_motorised:
        blocking_reasons.append(f"Valve {valve.valve_code} is a manual valve and cannot be operated remotely.")
    if not valve.is_active:
        blocking_reasons.append(f"Valve {valve.valve_code} is disabled in asset configuration.")
    if valve.maintenance_lockout:
        blocking_reasons.append(f"Valve {valve.valve_code} has an active maintenance safety lockout.")
    if not device_connected:
        blocking_reasons.append(f"Valve controller for {valve.valve_code} is disconnected.")

    if action == "set_position":
        if not valve.supports_position_control:
            blocking_reasons.append(f"Valve {valve.valve_code} actuator does not support partial percentage positioning.")
        elif position_pct is None or position_pct < 0 or position_pct > 100:
            blocking_reasons.append("Position percentage must be between 0 and 100.")

    connected_pipelines = db.scalars(
        select(Pipeline).where(
            Pipeline.is_active.is_(True),
            or_(Pipeline.upstream_valve_id == valve.id, Pipeline.downstream_valve_id == valve.id),
        )
    ).all()

    downstream_pressure_safe = True
    for pipe in connected_pipelines:
        if valve.downstream_pressure_bar is not None and valve.downstream_pressure_bar > pipe.max_pressure_bar:
            downstream_pressure_safe = False
            blocking_reasons.append(
                f"Downstream pressure ({valve.downstream_pressure_bar:.2f} bar) exceeds pipeline {pipe.segment_code} max ({pipe.max_pressure_bar:.2f} bar)."
            )

    # Check tank and pump conditions in connected zone
    tank_level_adequate = True
    zone = db.get(Zone, valve.zone_id) if valve.zone_id else None
    if valve.zone_id:
        zone_tanks = db.scalars(select(Tank).where(Tank.zone_id == valve.zone_id, Tank.is_active.is_(True))).all()
        for t in zone_tanks:
            if t.current_level_pct is not None and t.current_level_pct <= t.min_operating_pct and action == "open":
                tank_level_adequate = False
                warnings.append(f"Zone tank {t.name} is at low level ({t.current_level_pct:.1f}%).")
        zone_pumps = db.scalars(select(Pump).where(Pump.zone_id == valve.zone_id, Pump.is_active.is_(True))).all()
        for p in zone_pumps:
            if p.fault_state not in ("none", "", None):
                warnings.append(f"Zone pump {p.name} reports fault: {p.fault_state}.")

    # Check whether closing could isolate an active zone & whether alternate route exists
    isolates_active_zone = False
    alternate_route_available = True
    if action == "close" or (action == "set_position" and position_pct == 0):
        if zone and zone.operational_status == "active":
            zone_valves = db.scalars(
                select(Valve).where(
                    Valve.zone_id == zone.id,
                    Valve.is_active.is_(True),
                    Valve.id != valve.id,
                    Valve.confirmed_state.in_(["open", "partial"]),
                )
            ).all()
            if not zone_valves:
                isolates_active_zone = True
                alternate_route_available = False
                warnings.append(
                    f"Closing {valve.valve_code} may isolate active zone '{zone.name}' with no alternate open feed valve."
                )

    checks = {
        "device_connected": device_connected,
        "controllable": is_controllable,
        "tank_level_adequate": tank_level_adequate,
        "downstream_pressure_safe": downstream_pressure_safe,
        "isolates_active_zone": isolates_active_zone,
        "alternate_route_available": alternate_route_available,
        "connected_pipelines": [p.segment_code for p in connected_pipelines],
        "upstream_pressure_bar": valve.upstream_pressure_bar,
        "downstream_pressure_bar": valve.downstream_pressure_bar,
        "warnings": warnings,
        "blocking_reasons": blocking_reasons,
        "passed": len(blocking_reasons) == 0,
    }
    return checks


def operate_valve(
    db: Session,
    *,
    valve: Valve,
    action: str,
    position_pct: Optional[float],
    user: Optional[User],
    confirm: bool,
    idempotency_key: Optional[str] = None,
) -> dict[str, Any]:
    if action not in ("open", "close", "set_position"):
        raise SafetyInterlockError(f"Unsupported valve action '{action}'.")

    checks = evaluate_valve_safety(db, valve=valve, action=action, position_pct=position_pct)
    if not checks["passed"]:
        raise SafetyInterlockError("; ".join(checks["blocking_reasons"]), details={"safety_checks": checks})

    requested_state = "open" if action == "open" else ("closed" if action == "close" else "partial")
    requested_pos = 100.0 if action == "open" else (0.0 if action == "close" else float(position_pct or 0.0))

    preview_payload = {
        "target_asset": f"{valve.name} ({valve.valve_code})",
        "current_confirmed_state": valve.confirmed_state,
        "current_confirmed_position_pct": valve.confirmed_position_pct,
        "requested_action": action,
        "requested_state": requested_state,
        "requested_position_pct": requested_pos if valve.supports_position_control or action in ("open", "close") else None,
        "confirmation_required": True,
        "audit_will_be_logged": True,
        "safety_checks": checks,
    }

    if not confirm:
        return {"preview": True, "command_preview": preview_payload, "command": None}

    valve.desired_state = requested_state
    if valve.supports_position_control:
        valve.desired_position_pct = requested_pos

    cmd = dispatch_asset_command(
        db,
        user=user,
        target_type="valve",
        target_id=valve.id,
        target_label=f"{valve.name} ({valve.valve_code})",
        action=action,
        payload={"state": requested_state, "position_pct": requested_pos},
        safety_checks=checks,
        previous_state={
            "confirmed_state": valve.confirmed_state,
            "confirmed_position_pct": valve.confirmed_position_pct,
        },
        idempotency_key=idempotency_key,
    )
    db.commit()
    return {"preview": False, "command_preview": preview_payload, "command": cmd}
