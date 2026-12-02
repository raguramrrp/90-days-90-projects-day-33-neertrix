import math
import uuid
from datetime import timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings, to_ist, utc_now
from app.database.session import get_db
from app.models.auth import User
from app.models.complaints import Complaint, ComplaintAttachment
from app.models.infrastructure import Pipeline
from app.schemas.common import ComplaintCreateRequest, ComplaintUpdateRequest
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_alert_and_notify

router = APIRouter(prefix="/complaints", tags=["Complaints Management"])


def _find_nearest_pipeline_id(db: Session, lat: Optional[float], lng: Optional[float]) -> Optional[int]:
    if lat is None or lng is None:
        return None
    pipes = db.scalars(select(Pipeline).where(Pipeline.is_active.is_(True))).all()
    best_id: Optional[int] = None
    best_dist = float("inf")
    for p in pipes:
        for pt in p.coordinates_geojson or []:
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                d = math.hypot(lat - float(pt[1]), lng - float(pt[0]))
                if d < best_dist:
                    best_dist = d
                    best_id = p.id
    return best_id if best_dist < 0.02 else None


def _serialize_complaint(c: Complaint, users_map: dict[int, str]) -> dict:
    return {
        "id": c.id,
        "complaint_number": c.complaint_number,
        "submitted_at_ist": to_ist(c.submitted_at).isoformat(),
        "zone_id": c.zone_id,
        "area_name": c.area_name,
        "street_name": c.street_name,
        "household_ref": c.household_ref,
        "category": c.category,
        "description": c.description,
        "latitude": c.latitude,
        "longitude": c.longitude,
        "linked_pipeline_id": c.linked_pipeline_id,
        "linked_anomaly_id": c.linked_anomaly_id,
        "priority": c.priority,
        "assigned_operator_id": c.assigned_operator_id,
        "assigned_operator_name": users_map.get(c.assigned_operator_id) if c.assigned_operator_id else None,
        "status": c.status,
        "resolution_notes": c.resolution_notes,
        "rejection_reason": c.rejection_reason,
        "closed_at_ist": to_ist(c.closed_at).isoformat() if c.closed_at else None,
        "attachments": [{"id": a.id, "filename": a.filename, "size_bytes": a.size_bytes} for a in c.attachments],
    }


@router.get("")
def list_complaints(
    status: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    area: Optional[str] = None,
    _: User = Depends(require_permissions("complaints.read")),
    db: Session = Depends(get_db),
):
    q = select(Complaint).order_by(Complaint.submitted_at.desc())
    if status:
        q = q.where(Complaint.status == status)
    if category:
        q = q.where(Complaint.category == category)
    if priority:
        q = q.where(Complaint.priority == priority)
    if area:
        q = q.where(Complaint.area_name.ilike(f"%{area}%"))
    rows = db.scalars(q).all()
    users_map = {u.id: u.full_name for u in db.scalars(select(User)).unique().all()}
    return [_serialize_complaint(c, users_map) for c in rows]


@router.post("", status_code=201)
def create_complaint(
    payload: ComplaintCreateRequest,
    current_user: User = Depends(require_permissions("complaints.manage")),
    db: Session = Depends(get_db),
):
    now = utc_now()
    number = f"C-{now.strftime('%y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    linked_pipe = _find_nearest_pipeline_id(db, payload.latitude, payload.longitude)
    c = Complaint(
        complaint_number=number,
        submitted_at=now,
        zone_id=payload.zone_id,
        area_name=payload.area_name,
        street_name=payload.street_name,
        household_ref=payload.household_ref,
        category=payload.category,
        description=payload.description,
        latitude=payload.latitude,
        longitude=payload.longitude,
        linked_pipeline_id=linked_pipe,
        priority=payload.priority,
        status="received",
    )
    db.add(c)
    db.flush()

    if payload.priority in ("high", "critical"):
        create_alert_and_notify(
            db,
            category="high_priority_complaint",
            severity=payload.priority,
            title=f"High-priority complaint {number}: {payload.category.replace('_', ' ')}",
            description=f"{payload.area_name} / {payload.street_name} — {payload.description[:140]}",
            asset_type="pipeline" if linked_pipe else "complaint",
            asset_id=linked_pipe or c.id,
            zone_id=payload.zone_id,
        )

    record_audit_log(
        db, user=current_user, category="complaint", action="create_complaint",
        asset_type="complaint", asset_id=c.id, asset_label=number, outcome="confirmed",
    )
    db.commit()
    return {"id": c.id, "complaint_number": c.complaint_number, "linked_pipeline_id": linked_pipe}


@router.patch("/{complaint_id}")
def update_complaint(
    complaint_id: int,
    payload: ComplaintUpdateRequest,
    current_user: User = Depends(require_permissions("complaints.manage")),
    db: Session = Depends(get_db),
):
    c = db.get(Complaint, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    prev = {"status": c.status, "priority": c.priority, "assigned_operator_id": c.assigned_operator_id}
    if payload.status == "rejected" and not payload.rejection_reason:
        raise HTTPException(status_code=400, detail="Rejection reason is required when rejecting a complaint.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    if payload.status in ("resolved", "rejected"):
        c.closed_at = utc_now()
    elif payload.status == "reopened":
        c.closed_at = None

    record_audit_log(
        db, user=current_user, category="complaint", action="update_complaint",
        asset_type="complaint", asset_id=c.id, asset_label=c.complaint_number,
        previous_state=prev, requested_state=payload.model_dump(exclude_unset=True), outcome="confirmed",
    )
    db.commit()
    return {"id": c.id, "status": c.status}


@router.post("/{complaint_id}/attachments", status_code=201)
async def upload_complaint_attachment(
    complaint_id: int,
    file: UploadFile = File(...),
    _: User = Depends(require_permissions("complaints.manage")),
    db: Session = Depends(get_db),
):
    c = db.get(Complaint, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    content = await file.read()
    safe_name = f"{c.complaint_number}_{uuid.uuid4().hex[:6]}_{Path(file.filename or 'attachment').name}"
    target = settings.upload_path / safe_name
    target.write_bytes(content)

    att = ComplaintAttachment(
        complaint_id=c.id,
        filename=file.filename or safe_name,
        stored_path=str(target),
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
    )
    db.add(att)
    db.commit()
    return {"id": att.id, "filename": att.filename, "size_bytes": att.size_bytes}


@router.get("/summary")
def complaints_summary(_: User = Depends(require_permissions("complaints.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Complaint)).all()
    open_statuses = {"received", "under_review", "assigned", "in_progress", "reopened"}
    by_area: dict[str, int] = {}
    by_category: dict[str, int] = {}
    street_counts: dict[str, int] = {}
    resolution_hours: list[float] = []

    for c in rows:
        by_area[c.area_name] = by_area.get(c.area_name, 0) + 1
        by_category[c.category] = by_category.get(c.category, 0) + 1
        key = f"{c.area_name} — {c.street_name}"
        street_counts[key] = street_counts.get(key, 0) + 1
        if c.closed_at and c.submitted_at:
            sub = c.submitted_at if c.submitted_at.tzinfo else c.submitted_at.replace(tzinfo=timezone.utc)
            cls = c.closed_at if c.closed_at.tzinfo else c.closed_at.replace(tzinfo=timezone.utc)
            resolution_hours.append(max(0.0, (cls - sub).total_seconds() / 3600.0))

    repeated = [{"location": k, "count": v} for k, v in street_counts.items() if v >= 2]
    return {
        "total_complaints": len(rows),
        "open_complaints": sum(1 for c in rows if c.status in open_statuses),
        "high_priority_complaints": sum(1 for c in rows if c.priority in ("high", "critical") and c.status in open_statuses),
        "pending_assignments": sum(1 for c in rows if c.assigned_operator_id is None and c.status in open_statuses),
        "avg_resolution_hours": round(sum(resolution_hours) / len(resolution_hours), 2) if resolution_hours else None,
        "by_area": by_area,
        "by_category": by_category,
        "repeated_locations": sorted(repeated, key=lambda x: x["count"], reverse=True),
    }
