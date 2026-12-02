from datetime import date, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ist_now
from app.core.exceptions import NeertrixError
from app.models.geography import Zone
from app.models.infrastructure import Pump, Tank
from app.models.operations import DistributionSchedule, ScheduleException


def schedule_applies_on_date(schedule: DistributionSchedule, target_date: date) -> bool:
    """Evaluate whether a distribution schedule applies on a given Asia/Kolkata calendar date."""
    if schedule.is_active is False or schedule.status in ("paused", "completed"):
        return False
    if schedule.start_date and target_date < schedule.start_date:
        return False
    if schedule.end_date and target_date > schedule.end_date:
        return False

    rec = schedule.recurrence_type
    if rec == "daily":
        return True
    if rec == "odd_date":
        return target_date.day % 2 == 1
    if rec == "even_date":
        return target_date.day % 2 == 0
    if rec == "alternate_day":
        anchor = schedule.start_date or target_date
        return ((target_date - anchor).days % 2) == 0
    if rec == "weekdays":
        return target_date.weekday() in (schedule.weekdays or [])
    if rec == "custom_range":
        return bool(schedule.start_date and schedule.end_date and schedule.start_date <= target_date <= schedule.end_date)
    return False


def _times_overlap(s1, e1, s2, e2) -> bool:
    return max(s1, s2) < min(e1, e2)


def validate_schedule_safeguards(
    db: Session,
    *,
    candidate: DistributionSchedule,
    exclude_schedule_id: Optional[int] = None,
) -> list[str]:
    """
    Validate tank capacity, pressure limits, pump availability, and schedule conflicts.
    Returns list of human-readable conflict/safety errors (empty if safe).
    """
    errors: list[str] = []
    if candidate.supply_start_time >= candidate.supply_end_time:
        errors.append("Supply start time must be earlier than supply end time.")

    zone = db.get(Zone, candidate.zone_id)
    tank = db.get(Tank, candidate.source_tank_id)
    if not zone:
        errors.append("Selected distribution zone does not exist.")
    if not tank:
        errors.append("Selected source tank does not exist.")
    elif not tank.is_active:
        errors.append(f"Source tank {tank.name} is disabled.")
    else:
        if tank.current_level_pct is not None and tank.current_level_pct <= tank.min_operating_pct:
            errors.append(
                f"Tank {tank.name} current level ({tank.current_level_pct:.1f}%) is at or below minimum operating threshold ({tank.min_operating_pct:.1f}%)."
            )
        pumps = db.scalars(select(Pump).where(Pump.tank_id == tank.id, Pump.is_active.is_(True))).all()
        if pumps and all(p.maintenance_lockout for p in pumps):
            errors.append(f"All pumps feeding {tank.name} are under maintenance lockout.")

    if zone and (candidate.target_pressure_bar < zone.target_pressure_min_bar or candidate.target_pressure_bar > zone.target_pressure_max_bar):
        errors.append(
            f"Schedule target pressure ({candidate.target_pressure_bar:.2f} bar) outside zone limits ({zone.target_pressure_min_bar:.2f}-{zone.target_pressure_max_bar:.2f} bar)."
        )

    existing = db.scalars(select(DistributionSchedule).where(DistributionSchedule.is_active.is_(True))).all()
    check_date = candidate.start_date or ist_now().date()
    for other in existing:
        if exclude_schedule_id and other.id == exclude_schedule_id:
            continue
        same_zone = other.zone_id == candidate.zone_id
        same_route = candidate.route_id is not None and other.route_id == candidate.route_id
        if not (same_zone or same_route):
            continue
        if not _times_overlap(candidate.supply_start_time, candidate.supply_end_time, other.supply_start_time, other.supply_end_time):
            continue
        # Check next 14 days in Asia/Kolkata to catch overlapping recurrence patterns
        for offset in range(14):
            d = check_date + timedelta(days=offset)
            if schedule_applies_on_date(candidate, d) and schedule_applies_on_date(other, d):
                reason = "same zone" if same_zone else "shared constrained supply route"
                errors.append(
                    f"Schedule conflicts with '{other.name}' ({other.schedule_code}) on {d.isoformat()} ({reason}, overlapping time window)."
                )
                break

    return errors


def build_upcoming_calendar(db: Session, days: int = 7) -> list[dict]:
    """Generate upcoming Asia/Kolkata distribution calendar including exceptions."""
    today = ist_now().date()
    schedules = db.scalars(select(DistributionSchedule).where(DistributionSchedule.is_active.is_(True))).all()
    exceptions = db.scalars(
        select(ScheduleException).where(ScheduleException.exception_date >= today)
    ).all()
    zones = {z.id: z for z in db.scalars(select(Zone)).all()}

    events: list[dict] = []
    for offset in range(days):
        d = today + timedelta(days=offset)
        for sched in schedules:
            if not schedule_applies_on_date(sched, d):
                continue
            exc = next(
                (
                    e
                    for e in exceptions
                    if e.exception_date == d and (e.schedule_id == sched.id or e.zone_id == sched.zone_id)
                ),
                None,
            )
            start_t = exc.override_start_time if (exc and exc.override_start_time) else sched.supply_start_time
            end_t = exc.override_end_time if (exc and exc.override_end_time) else sched.supply_end_time
            zone = zones.get(sched.zone_id)
            events.append(
                {
                    "date": d.isoformat(),
                    "day_label": d.strftime("%a (%d %b)"),
                    "parity": "Odd" if d.day % 2 == 1 else "Even",
                    "schedule_id": sched.id,
                    "schedule_code": sched.schedule_code,
                    "schedule_name": sched.name,
                    "zone_id": sched.zone_id,
                    "zone_name": zone.name if zone else f"Zone #{sched.zone_id}",
                    "start_time": start_t.strftime("%H:%M"),
                    "end_time": end_t.strftime("%H:%M"),
                    "status": exc.exception_type if exc else sched.status,
                    "exception_reason": exc.reason if exc else None,
                    "timezone": "Asia/Kolkata",
                }
            )
    return events


def assert_schedule_valid(db: Session, candidate: DistributionSchedule, exclude_id: Optional[int] = None) -> None:
    errs = validate_schedule_safeguards(db, candidate=candidate, exclude_schedule_id=exclude_id)
    if errs:
        raise NeertrixError("; ".join(errs), status_code=409, code="SCHEDULE_CONFLICT")
