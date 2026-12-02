from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.anomaly_detector import run_anomaly_detection_scan
from app.analytics.water_balance import compute_water_balance
from app.core.config import to_ist, utc_now
from app.database.session import get_db
from app.models.auth import User
from app.models.geography import Zone
from app.models.infrastructure import Pipeline, Pump, Sensor, Valve
from app.models.intelligence import Alert, Anomaly
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Intelligence, Alerts, Water Balance & Pressure"])


@router.get("/anomalies")
def list_anomalies(
    status: Optional[str] = None,
    _: User = Depends(require_permissions("anomalies.read")),
    db: Session = Depends(get_db),
):
    q = select(Anomaly).order_by(Anomaly.detected_at.desc())
    if status:
        q = q.where(Anomaly.status == status)
    return [
        {
            "id": a.id, "anomaly_code": a.anomaly_code,
            "detected_at_ist": to_ist(a.detected_at).isoformat(),
            "anomaly_type": a.anomaly_type, "asset_type": a.asset_type, "asset_id": a.asset_id,
            "asset_label": a.asset_label, "zone_id": a.zone_id, "severity": a.severity,
            "anomaly_score": a.anomaly_score, "evidence": a.evidence,
            "explanation": a.explanation, "status": a.status,
            "resolution_notes": a.resolution_notes,
        }
        for a in db.scalars(q).all()
    ]


@router.post("/anomalies/scan")
def trigger_anomaly_scan(
    _: User = Depends(require_permissions("anomalies.manage")),
    db: Session = Depends(get_db),
):
    return run_anomaly_detection_scan(db)


@router.patch("/anomalies/{anomaly_id}")
def update_anomaly_status(
    anomaly_id: int,
    status_value: str,
    resolution_notes: Optional[str] = None,
    current_user: User = Depends(require_permissions("anomalies.manage")),
    db: Session = Depends(get_db),
):
    anm = db.get(Anomaly, anomaly_id)
    if not anm:
        raise HTTPException(status_code=404, detail="Anomaly not found.")
    anm.status = status_value
    if resolution_notes is not None:
        anm.resolution_notes = resolution_notes
    if status_value in ("resolved", "dismissed", "confirmed"):
        anm.resolved_by_user_id = current_user.id
        anm.resolved_at = utc_now()
    db.commit()
    return {"id": anm.id, "status": anm.status}


@router.get("/alerts")
def list_alerts(
    resolution_status: Optional[str] = None,
    _: User = Depends(require_permissions("alerts.read")),
    db: Session = Depends(get_db),
):
    q = select(Alert).order_by(Alert.triggered_at.desc())
    if resolution_status:
        q = q.where(Alert.resolution_status == resolution_status)
    return [
        {
            "id": a.id, "alert_code": a.alert_code, "category": a.category, "severity": a.severity,
            "asset_type": a.asset_type, "asset_id": a.asset_id, "asset_label": a.asset_label,
            "zone_id": a.zone_id, "title": a.title, "description": a.description,
            "supporting_measurements": a.supporting_measurements,
            "acknowledgement_status": a.acknowledgement_status,
            "resolution_status": a.resolution_status,
            "triggered_at_ist": to_ist(a.triggered_at).isoformat(),
        }
        for a in db.scalars(q).all()
    ]


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    current_user: User = Depends(require_permissions("alerts.manage")),
    db: Session = Depends(get_db),
):
    a = db.get(Alert, alert_id)
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found.")
    a.acknowledgement_status = "acknowledged"
    a.acknowledged_by_user_id = current_user.id
    a.acknowledged_at = utc_now()
    if a.resolution_status == "open":
        a.resolution_status = "in_progress"
    db.commit()
    return {"id": a.id, "acknowledgement_status": a.acknowledgement_status}


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    _: User = Depends(require_permissions("alerts.manage")),
    db: Session = Depends(get_db),
):
    a = db.get(Alert, alert_id)
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found.")
    a.resolution_status = "resolved"
    a.resolved_at = utc_now()
    db.commit()
    return {"id": a.id, "resolution_status": a.resolution_status}


@router.get("/water-balance")
def get_water_balance(
    zone_id: Optional[int] = None,
    _: User = Depends(require_permissions("analytics.read")),
    db: Session = Depends(get_db),
):
    return compute_water_balance(db, zone_id=zone_id)


@router.get("/pressure/summary")
def get_pressure_summary(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    zones = db.scalars(select(Zone).where(Zone.is_active.is_(True))).all()
    pipes = db.scalars(select(Pipeline).where(Pipeline.is_active.is_(True))).all()
    sensors = db.scalars(select(Sensor).where(Sensor.sensor_type == "pressure", Sensor.is_active.is_(True))).all()
    vfd_pumps = db.scalars(select(Pump).where(Pump.vfd_supported.is_(True), Pump.is_active.is_(True))).all()
    prv_valves = db.scalars(select(Valve).where(Valve.valve_type == "prv", Valve.is_active.is_(True))).all()

    by_zone_sensors: dict[int, list[float]] = {}
    for s in sensors:
        if s.zone_id and s.latest_value is not None and s.health_status == "online":
            by_zone_sensors.setdefault(s.zone_id, []).append(s.latest_value)

    zone_items = []
    for z in zones:
        vals = by_zone_sensors.get(z.id, [])
        avg_p = round(sum(vals) / len(vals), 2) if vals else None
        zone_items.append(
            {
                "zone_id": z.id, "code": z.code, "name": z.name,
                "current_pressure_bar": avg_p,
                "target_min_bar": z.target_pressure_min_bar,
                "target_max_bar": z.target_pressure_max_bar,
                "pressure_variation_bar": round(max(vals) - min(vals), 2) if len(vals) > 1 else None,
                "in_range": (z.target_pressure_min_bar <= avg_p <= z.target_pressure_max_bar) if avg_p is not None else None,
            }
        )

    return {
        "has_pressure_control_hardware": len(vfd_pumps) > 0 or len(prv_valves) > 0,
        "vfd_pumps_count": len(vfd_pumps),
        "prv_valves_count": len(prv_valves),
        "zones": zone_items,
        "pipelines": [
            {
                "pipeline_id": p.id, "segment_code": p.segment_code, "name": p.name,
                "expected_pressure_bar": p.expected_pressure_bar,
                "min_pressure_bar": p.min_pressure_bar,
                "max_pressure_bar": p.max_pressure_bar,
                "operational_status": p.operational_status,
            }
            for p in pipes
        ],
    }


@router.patch("/pressure/zones/{zone_id}")
def update_zone_pressure_target(
    zone_id: int,
    target_min_bar: float,
    target_max_bar: float,
    current_user: User = Depends(require_permissions("pressure.manage")),
    db: Session = Depends(get_db),
):
    if target_min_bar < 0 or target_min_bar >= target_max_bar or target_max_bar > 10.0:
        raise HTTPException(status_code=400, detail="Invalid pressure bounds (must satisfy 0 <= min < max <= 10 bar).")
    z = db.get(Zone, zone_id)
    if not z:
        raise HTTPException(status_code=404, detail="Zone not found.")
    prev = {"min": z.target_pressure_min_bar, "max": z.target_pressure_max_bar}
    z.target_pressure_min_bar = target_min_bar
    z.target_pressure_max_bar = target_max_bar
    record_audit_log(
        db, user=current_user, category="pressure_target", action="update_zone_pressure_target",
        asset_type="zone", asset_id=z.id, asset_label=z.name,
        previous_state=prev, requested_state={"min": target_min_bar, "max": target_max_bar},
        outcome="confirmed",
    )
    db.commit()
    return {"zone_id": z.id, "target_min_bar": target_min_bar, "target_max_bar": target_max_bar}
