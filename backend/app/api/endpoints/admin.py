from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import to_ist, utc_now
from app.database.session import get_db
from app.models.audit import AuditLog, SystemSetting
from app.models.auth import User
from app.models.complaints import MaintenanceRecord
from app.models.infrastructure import Pump, Valve
from app.models.intelligence import NotificationRecord
from app.schemas.common import MaintenanceCreateRequest
from app.security.auth import get_current_user
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Administration, Audit, Maintenance & Notifications"])


@router.get("/audit-logs")
def list_audit_logs(
    category: Optional[str] = None,
    asset_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    _: User = Depends(require_permissions("audit.read")),
    db: Session = Depends(get_db),
):
    q = select(AuditLog).order_by(AuditLog.recorded_at.desc()).limit(min(limit, 300))
    if category:
        q = q.where(AuditLog.category == category)
    if asset_type:
        q = q.where(AuditLog.asset_type == asset_type)
    if search:
        q = q.where(
            (AuditLog.asset_label.ilike(f"%{search}%"))
            | (AuditLog.action.ilike(f"%{search}%"))
            | (AuditLog.username.ilike(f"%{search}%"))
        )
    return [
        {
            "id": a.id,
            "username": a.username,
            "category": a.category,
            "action": a.action,
            "asset_type": a.asset_type,
            "asset_id": a.asset_id,
            "asset_label": a.asset_label,
            "previous_state": a.previous_state,
            "requested_state": a.requested_state,
            "final_confirmed_state": a.final_confirmed_state,
            "command_uid": a.command_uid,
            "device_acknowledgement": a.device_acknowledgement,
            "outcome": a.outcome,
            "failure_reason": a.failure_reason,
            "recorded_at_ist": to_ist(a.recorded_at).isoformat(),
        }
        for a in db.scalars(q).all()
    ]


@router.get("/settings")
def get_settings(
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(SystemSetting)).all()
    return {
        r.key: {"value": r.value_json, "description": r.description}
        for r in rows
    }


@router.put("/settings/{key}")
def update_setting(
    key: str,
    value: dict[str, Any],
    current_user: User = Depends(require_permissions("settings.manage")),
    db: Session = Depends(get_db),
):
    setting = db.get(SystemSetting, key)
    if not setting:
        raise HTTPException(status_code=404, detail="Setting key not found.")
    prev = dict(setting.value_json)
    setting.value_json = value
    setting.updated_by_user_id = current_user.id
    record_audit_log(
        db,
        user=current_user,
        category="system_setting",
        action=f"update_setting_{key}",
        asset_type="setting",
        asset_label=key,
        previous_state=prev,
        requested_state=value,
        outcome="confirmed",
    )
    db.commit()
    return {"key": key, "value": setting.value_json}


@router.get("/maintenance")
def list_maintenance(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": m.id,
            "asset_type": m.asset_type,
            "asset_id": m.asset_id,
            "asset_label": m.asset_label,
            "maintenance_type": m.maintenance_type,
            "lockout_active": m.lockout_active,
            "description": m.description,
            "scheduled_start_ist": to_ist(m.scheduled_start).isoformat(),
            "status": m.status,
        }
        for m in db.scalars(select(MaintenanceRecord).order_by(MaintenanceRecord.scheduled_start.desc())).all()
    ]


@router.post("/maintenance", status_code=201)
def create_maintenance(
    payload: MaintenanceCreateRequest,
    current_user: User = Depends(require_permissions("maintenance.manage")),
    db: Session = Depends(get_db),
):
    rec = MaintenanceRecord(**payload.model_dump(), performed_by_user_id=current_user.id)
    db.add(rec)
    if payload.lockout_active:
        if payload.asset_type == "pump":
            p = db.get(Pump, payload.asset_id)
            if p:
                p.maintenance_lockout = True
        elif payload.asset_type == "valve":
            v = db.get(Valve, payload.asset_id)
            if v:
                v.maintenance_lockout = True
    record_audit_log(
        db, user=current_user, category="asset_config", action="create_maintenance_record",
        asset_type=payload.asset_type, asset_id=payload.asset_id, asset_label=payload.asset_label,
        requested_state={"lockout_active": payload.lockout_active}, outcome="confirmed",
    )
    db.commit()
    return {"id": rec.id}


@router.get("/notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(NotificationRecord)
        .where(NotificationRecord.user_id == current_user.id)
        .order_by(NotificationRecord.created_at.desc())
        .limit(40)
    ).all()
    return {
        "unread_count": sum(1 for n in rows if not n.is_read),
        "items": [
            {
                "id": n.id, "title": n.title, "message": n.message,
                "severity": n.severity, "is_read": n.is_read,
                "created_at_ist": to_ist(n.created_at).isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.get(NotificationRecord, notification_id)
    if n and n.user_id == current_user.id:
        n.is_read = True
        n.read_at = utc_now()
        db.commit()
    return {"ok": True}
