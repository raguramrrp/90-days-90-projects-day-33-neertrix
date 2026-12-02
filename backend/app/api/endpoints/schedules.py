from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.scheduling import assert_schedule_valid, build_upcoming_calendar
from app.database.session import get_db
from app.models.auth import User
from app.models.geography import Zone
from app.models.operations import DistributionSchedule, ScheduleException
from app.schemas.common import ScheduleCreateRequest, ScheduleExceptionCreateRequest
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/schedules", tags=["Distribution Schedules"])


@router.get("")
def list_schedules(_: User = Depends(require_permissions("schedule.read")), db: Session = Depends(get_db)):
    zones = {z.id: z.name for z in db.scalars(select(Zone)).all()}
    return [
        {
            "id": s.id, "schedule_code": s.schedule_code, "name": s.name,
            "zone_id": s.zone_id, "zone_name": zones.get(s.zone_id, f"Zone #{s.zone_id}"),
            "source_tank_id": s.source_tank_id, "route_id": s.route_id,
            "recurrence_type": s.recurrence_type, "weekdays": s.weekdays,
            "start_date": s.start_date.isoformat() if s.start_date else None,
            "end_date": s.end_date.isoformat() if s.end_date else None,
            "supply_start_time": s.supply_start_time.strftime("%H:%M"),
            "supply_end_time": s.supply_end_time.strftime("%H:%M"),
            "target_pressure_bar": s.target_pressure_bar,
            "max_flow_lpm": s.max_flow_lpm,
            "priority": s.priority, "status": s.status,
            "is_active": s.is_active,
        }
        for s in db.scalars(select(DistributionSchedule).order_by(DistributionSchedule.id)).all()
    ]


@router.post("", status_code=201)
def create_schedule(
    payload: ScheduleCreateRequest,
    current_user: User = Depends(require_permissions("schedule.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(DistributionSchedule).where(DistributionSchedule.schedule_code == payload.schedule_code)):
        raise HTTPException(status_code=409, detail="Schedule code already exists.")
    sched = DistributionSchedule(**payload.model_dump())
    assert_schedule_valid(db, sched)
    db.add(sched)
    db.flush()
    record_audit_log(
        db, user=current_user, category="schedule_change", action="create_schedule",
        asset_type="schedule", asset_id=sched.id, asset_label=sched.name,
        requested_state={"recurrence_type": sched.recurrence_type, "zone_id": sched.zone_id},
        outcome="confirmed",
    )
    db.commit()
    return {"id": sched.id, "schedule_code": sched.schedule_code}


@router.patch("/{schedule_id}/status")
def update_schedule_status(
    schedule_id: int,
    status_value: str,
    current_user: User = Depends(require_permissions("schedule.manage")),
    db: Session = Depends(get_db),
):
    sched = db.get(DistributionSchedule, schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    prev = {"status": sched.status}
    sched.status = status_value
    record_audit_log(
        db, user=current_user, category="schedule_change", action="override_schedule",
        asset_type="schedule", asset_id=sched.id, asset_label=sched.name,
        previous_state=prev, requested_state={"status": status_value}, outcome="confirmed",
    )
    db.commit()
    return {"id": sched.id, "status": sched.status}


@router.delete("/{schedule_id}")
def delete_schedule(
    schedule_id: int,
    current_user: User = Depends(require_permissions("schedule.manage")),
    db: Session = Depends(get_db),
):
    sched = db.get(DistributionSchedule, schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    name = sched.name
    db.delete(sched)
    record_audit_log(
        db, user=current_user, category="schedule_change", action="delete_schedule",
        asset_type="schedule", asset_id=schedule_id, asset_label=name, outcome="confirmed",
    )
    db.commit()
    return {"deleted": True}


@router.get("/exceptions")
def list_exceptions(_: User = Depends(require_permissions("schedule.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": e.id, "schedule_id": e.schedule_id, "zone_id": e.zone_id,
            "exception_date": e.exception_date.isoformat(),
            "exception_type": e.exception_type, "reason": e.reason,
        }
        for e in db.scalars(select(ScheduleException).order_by(ScheduleException.exception_date)).all()
    ]


@router.post("/exceptions", status_code=201)
def create_exception(
    payload: ScheduleExceptionCreateRequest,
    current_user: User = Depends(require_permissions("schedule.manage")),
    db: Session = Depends(get_db),
):
    exc = ScheduleException(**payload.model_dump(), created_by_user_id=current_user.id)
    db.add(exc)
    record_audit_log(
        db, user=current_user, category="schedule_change", action="create_schedule_exception",
        asset_type="schedule_exception", asset_label=payload.exception_type,
        requested_state={"date": payload.exception_date.isoformat(), "reason": payload.reason},
        outcome="confirmed",
    )
    db.commit()
    return {"id": exc.id}


@router.get("/calendar")
def get_calendar(
    days: int = 7,
    _: User = Depends(require_permissions("schedule.read")),
    db: Session = Depends(get_db),
):
    return build_upcoming_calendar(db, days=min(days, 31))
