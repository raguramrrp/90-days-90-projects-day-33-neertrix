from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import to_ist, utc_now
from app.database.session import get_db
from app.models.auth import User
from app.models.geography import Zone
from app.models.household import Household, HouseholdMeter
from app.models.telemetry import HouseholdReading
from app.schemas.common import HouseholdCreateRequest, HouseholdReadingCreateRequest
from app.security.rbac import has_permission, require_permissions
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_alert_and_notify

router = APIRouter(prefix="/households", tags=["Household Water Usage"])


@router.get("")
def list_households(
    zone_id: Optional[int] = None,
    street: Optional[str] = None,
    current_user: User = Depends(require_permissions("household.aggregate.read")),
    db: Session = Depends(get_db),
):
    """
    Privacy-enforced household listing:
    Only roles with `household.detail.read` receive individual meter IDs and protected labels.
    Other roles receive anonymized aggregate indicators only.
    """
    can_view_detail = has_permission(current_user, "household.detail.read")
    q = select(Household).where(Household.is_active.is_(True))
    if zone_id:
        q = q.where(Household.zone_id == zone_id)
    if street:
        q = q.where(Household.street_name.ilike(f"%{street}%"))
    households = db.scalars(q.order_by(Household.id)).all()
    meters = {m.household_id: m for m in db.scalars(select(HouseholdMeter)).all()}
    zones = {z.id: z.name for z in db.scalars(select(Zone)).all()}

    if not can_view_detail:
        return {
            "privacy_mode": "aggregated_only",
            "message": "Individual household identifiers are restricted to authorised roles.",
            "items": [],
        }

    items = []
    for h in households:
        m = meters.get(h.id)
        items.append(
            {
                "id": h.id,
                "household_ref": h.household_ref,
                "zone_id": h.zone_id,
                "zone_name": zones.get(h.zone_id, f"Zone #{h.zone_id}"),
                "street_name": h.street_name,
                "occupant_label": h.occupant_label_protected if h.location_authorized or can_view_detail else "Restricted",
                "meter_id": m.meter_id if m else None,
                "meter_type": m.meter_type if m else None,
                "current_reading_liters": m.current_reading_liters if m else None,
                "previous_reading_liters": m.previous_reading_liters if m else None,
                "status": m.status if m else "unassigned",
                "last_reading_ist": to_ist(m.last_reading_at).isoformat() if (m and m.last_reading_at) else None,
            }
        )
    return {"privacy_mode": "authorized_detail", "items": items}


@router.post("", status_code=201)
def register_household_and_meter(
    payload: HouseholdCreateRequest,
    current_user: User = Depends(require_permissions("household.manage")),
    db: Session = Depends(get_db),
):
    if not db.get(Zone, payload.zone_id):
        raise HTTPException(status_code=404, detail="Zone not found.")
    if db.scalar(select(Household).where(Household.household_ref == payload.household_ref)):
        raise HTTPException(status_code=409, detail="Household reference already exists.")
    if db.scalar(select(HouseholdMeter).where(HouseholdMeter.meter_id == payload.meter_id)):
        raise HTTPException(status_code=409, detail="Meter ID already exists.")

    hh = Household(
        household_ref=payload.household_ref,
        zone_id=payload.zone_id,
        street_id=payload.street_id,
        street_name=payload.street_name,
        occupant_label_protected=payload.occupant_label_protected,
        latitude=payload.latitude if payload.location_authorized else None,
        longitude=payload.longitude if payload.location_authorized else None,
        location_authorized=payload.location_authorized,
    )
    db.add(hh)
    db.flush()

    meter = HouseholdMeter(
        meter_id=payload.meter_id,
        household_id=hh.id,
        meter_type=payload.meter_type,
        status="disconnected",
    )
    db.add(meter)
    record_audit_log(
        db, user=current_user, category="asset_config", action="register_household_meter",
        asset_type="household_meter", asset_label=payload.meter_id, outcome="confirmed",
    )
    db.commit()
    return {"household_id": hh.id, "meter_id": meter.meter_id}


@router.post("/meters/{meter_id}/readings")
def ingest_household_reading(
    meter_id: str,
    payload: HouseholdReadingCreateRequest,
    _: User = Depends(require_permissions("household.manage")),
    db: Session = Depends(get_db),
):
    meter = db.scalar(select(HouseholdMeter).where(HouseholdMeter.meter_id == meter_id))
    if not meter:
        raise HTTPException(status_code=404, detail="Household meter not found.")
    now = payload.recorded_at or utc_now()
    prev = meter.current_reading_liters
    delta = (payload.cumulative_liters - prev) if prev is not None else 0.0

    meter.previous_reading_liters = prev
    meter.current_reading_liters = payload.cumulative_liters
    meter.status = "active"
    meter.last_reading_at = now

    hr = HouseholdReading(
        meter_id=meter.id,
        cumulative_liters=payload.cumulative_liters,
        delta_liters=delta,
        flow_rate_lpm=payload.flow_rate_lpm,
        recorded_at=now,
    )
    db.add(hr)

    # Unusual household consumption check (e.g. > 2,500 L single-interval surge)
    if delta > 2500.0:
        create_alert_and_notify(
            db,
            category="unexpected_household_consumption",
            severity="warning",
            title=f"High household consumption spike on meter {meter.meter_id}",
            description=f"Recorded {delta:.1f} L interval consumption, exceeding typical household threshold.",
            asset_type="household_meter",
            asset_id=meter.id,
            asset_label=meter.meter_id,
            supporting_measurements={"delta_liters": delta},
        )

    db.commit()
    return {"meter_id": meter.meter_id, "delta_liters": round(delta, 2), "cumulative_liters": payload.cumulative_liters}


@router.get("/summary")
def household_usage_summary(
    zone_id: Optional[int] = None,
    days: int = 30,
    _: User = Depends(require_permissions("household.aggregate.read")),
    db: Session = Depends(get_db),
):
    now = utc_now()
    day_cutoff = now - timedelta(days=1)
    week_cutoff = now - timedelta(days=7)
    month_cutoff = now - timedelta(days=days)

    zones = {z.id: z.name for z in db.scalars(select(Zone)).all()}
    q = select(HouseholdMeter, Household).join(Household, HouseholdMeter.household_id == Household.id)
    if zone_id:
        q = q.where(Household.zone_id == zone_id)
    pairs = db.execute(q).all()

    total_meters = len(pairs)
    inactive_meters = sum(1 for m, _h in pairs if m.status in ("inactive", "disconnected", "fault"))

    meter_to_zone = {m.id: h.zone_id for m, h in pairs}
    readings = db.scalars(
        select(HouseholdReading).where(
            HouseholdReading.meter_id.in_(list(meter_to_zone.keys()) or [-1]),
            HouseholdReading.recorded_at >= month_cutoff,
        )
    ).all()

    daily_l = 0.0
    weekly_l = 0.0
    monthly_l = 0.0
    by_zone: dict[int, float] = {}
    by_day: dict[str, float] = {}

    for r in readings:
        val = max(0.0, r.delta_liters)
        monthly_l += val
        if r.recorded_at.replace(tzinfo=now.tzinfo) >= week_cutoff:
            weekly_l += val
        if r.recorded_at.replace(tzinfo=now.tzinfo) >= day_cutoff:
            daily_l += val
        zid = meter_to_zone.get(r.meter_id)
        if zid is not None:
            by_zone[zid] = by_zone.get(zid, 0.0) + val
        day_key = to_ist(r.recorded_at).strftime("%Y-%m-%d")
        by_day[day_key] = by_day.get(day_key, 0.0) + val

    return {
        "total_meters": total_meters,
        "active_meters": total_meters - inactive_meters,
        "inactive_or_disconnected_meters": inactive_meters,
        "daily_consumption_liters": round(daily_l, 2),
        "weekly_consumption_liters": round(weekly_l, 2),
        "monthly_consumption_liters": round(monthly_l, 2),
        "zone_aggregates": [
            {"zone_id": zid, "zone_name": zones.get(zid, f"Zone #{zid}"), "liters": round(liters, 2), "kiloliters": round(liters / 1000.0, 3)}
            for zid, liters in by_zone.items()
        ],
        "daily_trend": [{"date": d, "kiloliters": round(liters / 1000.0, 3)} for d, liters in sorted(by_day.items())],
    }
