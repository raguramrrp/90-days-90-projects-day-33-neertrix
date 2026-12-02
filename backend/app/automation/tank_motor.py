from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import utc_now
from app.core.exceptions import SafetyInterlockError
from app.devices.command_service import dispatch_asset_command
from app.models.auth import User
from app.models.infrastructure import Pump, Tank
from app.models.telemetry import TankReading
from app.services.notification_service import create_alert_and_notify


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_tank_volume_liters(capacity_liters: float, level_pct: Optional[float]) -> Optional[float]:
    if level_pct is None:
        return None
    clamped = max(0.0, min(100.0, float(level_pct)))
    return round(capacity_liters * (clamped / 100.0), 2)


def evaluate_pump_safety(db: Session, pump: Pump, action: str) -> dict[str, Any]:
    """
    Evaluate all motor safety interlocks before dispatching a start/stop command.
    Returns structured safety check results and blocks unsafe starts.
    """
    now = utc_now()
    tank = db.get(Tank, pump.tank_id) if pump.tank_id else None
    checks: dict[str, Any] = {
        "controller_connected": pump.connectivity_status == "online",
        "maintenance_lockout_clear": not pump.maintenance_lockout,
        "motor_fault_clear": pump.fault_state in ("none", "", None),
        "tank_sensor_healthy": True,
        "overflow_safe": True,
        "dry_run_safe": True,
        "restart_delay_elapsed": True,
        "min_run_time_satisfied": True,
        "blocking_reasons": [],
    }

    if not checks["controller_connected"]:
        checks["blocking_reasons"].append("Motor controller is disconnected or unreachable.")
    if not checks["maintenance_lockout_clear"]:
        checks["blocking_reasons"].append("Motor is under active maintenance lockout.")
    if not checks["motor_fault_clear"] and action == "start":
        checks["blocking_reasons"].append(f"Motor controller reports active fault: {pump.fault_state}.")

    if action == "start":
        if tank:
            if tank.sensor_status != "online" or tank.current_level_pct is None:
                checks["tank_sensor_healthy"] = False
                checks["blocking_reasons"].append("Connected tank level sensor is offline or has no verified reading.")
            elif tank.overflow_protection_enabled and tank.current_level_pct >= tank.max_safe_pct:
                checks["overflow_safe"] = False
                checks["blocking_reasons"].append(
                    f"Overflow protection active: tank level ({tank.current_level_pct:.1f}%) >= max safe ({tank.max_safe_pct:.1f}%)."
                )
            if pump.dry_run_protection_enabled and tank.inlet_flow_lpm is not None and tank.inlet_flow_lpm <= 0.1 and tank.current_level_pct is not None and tank.current_level_pct <= tank.min_operating_pct:
                checks["dry_run_safe"] = False
                checks["blocking_reasons"].append("Dry-run protection triggered: insufficient source level and zero inlet flow.")
        last_stopped = ensure_utc(pump.last_stopped_at)
        if last_stopped is not None:
            elapsed = (now - last_stopped).total_seconds()
            if elapsed < pump.restart_delay_seconds:
                checks["restart_delay_elapsed"] = False
                remaining = int(pump.restart_delay_seconds - elapsed)
                checks["blocking_reasons"].append(
                    f"Rapid switching guard: wait {remaining}s before restarting motor."
                )

    elif action == "stop" and pump.confirmed_state == "running":
        last_started = ensure_utc(pump.last_started_at)
        if last_started is not None:
            run_minutes = (now - last_started).total_seconds() / 60.0
            if run_minutes < pump.min_run_minutes:
                checks["min_run_time_satisfied"] = False
                checks["blocking_reasons"].append(
                    f"Minimum motor runtime ({pump.min_run_minutes} min) not yet reached (running {run_minutes:.1f} min). Use Emergency Stop if urgent."
                )

    checks["passed"] = len(checks["blocking_reasons"]) == 0
    return checks


def operate_pump(
    db: Session,
    *,
    pump: Pump,
    action: str,
    user: Optional[User],
    confirm: bool,
    idempotency_key: Optional[str] = None,
) -> dict[str, Any]:
    if action not in ("start", "stop", "emergency_stop"):
        raise SafetyInterlockError(f"Unsupported pump action '{action}'.")

    if action == "emergency_stop":
        checks = {"emergency_stop": True, "passed": True, "blocking_reasons": []}
        if not confirm:
            return {"preview": True, "action": action, "safety_checks": checks, "command": None}
        cmd = dispatch_asset_command(
            db,
            user=user,
            target_type="emergency_stop",
            target_id=pump.id,
            target_label=f"{pump.name} ({pump.pump_code})",
            action="emergency_stop",
            payload={"state": "stopped", "emergency": True},
            safety_checks=checks,
            previous_state={"confirmed_state": pump.confirmed_state},
            idempotency_key=idempotency_key,
        )
        db.commit()
        return {"preview": False, "action": action, "safety_checks": checks, "command": cmd}

    checks = evaluate_pump_safety(db, pump, action)
    if not checks["passed"]:
        raise SafetyInterlockError(
            "; ".join(checks["blocking_reasons"]),
            details={"safety_checks": checks},
        )
    if not confirm:
        return {"preview": True, "action": action, "safety_checks": checks, "command": None}

    pump.desired_state = "running" if action == "start" else "stopped"
    cmd = dispatch_asset_command(
        db,
        user=user,
        target_type="pump",
        target_id=pump.id,
        target_label=f"{pump.name} ({pump.pump_code})",
        action=action,
        payload={"state": pump.desired_state},
        safety_checks=checks,
        previous_state={"confirmed_state": pump.confirmed_state},
        idempotency_key=idempotency_key,
    )
    db.commit()
    return {"preview": False, "action": action, "safety_checks": checks, "command": cmd}


def ingest_tank_reading(
    db: Session,
    *,
    tank: Tank,
    level_pct: float,
    inlet_flow_lpm: Optional[float] = None,
    outlet_flow_lpm: Optional[float] = None,
) -> dict[str, Any]:
    """Record tank telemetry, update level/volume, raise alerts, and evaluate auto-fill rules."""
    now = utc_now()
    clamped_pct = max(0.0, min(100.0, float(level_pct)))
    volume = compute_tank_volume_liters(tank.capacity_liters, clamped_pct) or 0.0

    tank.current_level_pct = round(clamped_pct, 2)
    tank.current_volume_liters = volume
    if inlet_flow_lpm is not None:
        tank.inlet_flow_lpm = float(inlet_flow_lpm)
    if outlet_flow_lpm is not None:
        tank.outlet_flow_lpm = float(outlet_flow_lpm)
    tank.sensor_status = "online"
    tank.last_telemetry_at = now

    reading = TankReading(
        tank_id=tank.id,
        level_pct=tank.current_level_pct,
        volume_liters=volume,
        inlet_flow_lpm=inlet_flow_lpm,
        outlet_flow_lpm=outlet_flow_lpm,
        recorded_at=now,
    )
    db.add(reading)
    db.flush()

    alerts_created = []
    if clamped_pct <= tank.low_level_threshold_pct:
        alerts_created.append(
            create_alert_and_notify(
                db,
                category="low_tank_level",
                severity="high",
                title=f"Low water level in {tank.name}",
                description=f"Tank level ({clamped_pct:.1f}%) dropped below configured low threshold ({tank.low_level_threshold_pct:.1f}%).",
                asset_type="tank",
                asset_id=tank.id,
                asset_label=f"{tank.name} ({tank.tank_code})",
                zone_id=tank.zone_id,
                supporting_measurements={"level_pct": clamped_pct, "threshold_pct": tank.low_level_threshold_pct},
            ).alert_code
        )
    if clamped_pct >= tank.high_level_threshold_pct:
        alerts_created.append(
            create_alert_and_notify(
                db,
                category="high_tank_level",
                severity="warning" if clamped_pct < tank.max_safe_pct else "critical",
                title=f"High water level in {tank.name}",
                description=f"Tank level ({clamped_pct:.1f}%) reached high threshold ({tank.high_level_threshold_pct:.1f}%).",
                asset_type="tank",
                asset_id=tank.id,
                asset_label=f"{tank.name} ({tank.tank_code})",
                zone_id=tank.zone_id,
                supporting_measurements={"level_pct": clamped_pct, "max_safe_pct": tank.max_safe_pct},
            ).alert_code
        )

    automation_action = evaluate_tank_automation(db, tank)
    db.commit()
    return {
        "reading_id": reading.id,
        "level_pct": tank.current_level_pct,
        "volume_liters": volume,
        "alerts_created": alerts_created,
        "automation_action": automation_action,
    }


def evaluate_tank_automation(db: Session, tank: Tank) -> Optional[str]:
    """Evaluate configured auto-fill start/stop thresholds and max runtime protection."""
    if tank.current_level_pct is None:
        return None
    pumps = db.scalars(select(Pump).where(Pump.tank_id == tank.id, Pump.is_active.is_(True))).all()
    if not pumps:
        return None

    now = utc_now()
    for pump in pumps:
        # Max runtime protection applies even if auto_control_enabled is off
        if pump.confirmed_state == "running" and pump.last_started_at:
            elapsed_min = (now - ensure_utc(pump.last_started_at)).total_seconds() / 60.0
            if elapsed_min >= pump.max_run_minutes:
                create_alert_and_notify(
                    db,
                    category="motor_max_runtime",
                    severity="critical",
                    title=f"Motor {pump.name} exceeded max runtime",
                    description=f"Running {elapsed_min:.1f} min (limit {pump.max_run_minutes} min). Attempting safe stop.",
                    asset_type="pump",
                    asset_id=pump.id,
                    asset_label=pump.name,
                    zone_id=pump.zone_id,
                )
                try:
                    operate_pump(db, pump=pump, action="emergency_stop", user=None, confirm=True)
                    return f"emergency_stop:{pump.pump_code}"
                except Exception:
                    return f"runtime_alert:{pump.pump_code}"

        if not tank.auto_control_enabled:
            continue

        # Overflow protection stop
        if (tank.overflow_protection_enabled and tank.current_level_pct >= tank.max_safe_pct) or (
            tank.current_level_pct >= tank.auto_fill_stop_pct
        ):
            if pump.confirmed_state == "running":
                try:
                    operate_pump(db, pump=pump, action="stop", user=None, confirm=True)
                    return f"auto_stop:{pump.pump_code}"
                except Exception:
                    return f"auto_stop_blocked:{pump.pump_code}"

        # Low-level automatic fill start
        if tank.current_level_pct <= tank.auto_fill_start_pct and pump.confirmed_state != "running":
            try:
                operate_pump(db, pump=pump, action="start", user=None, confirm=True)
                return f"auto_start:{pump.pump_code}"
            except Exception:
                return f"auto_start_blocked:{pump.pump_code}"

    return None
