from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import utc_now
from app.models.geography import Zone
from app.models.household import Household, HouseholdMeter
from app.models.infrastructure import Sensor, Tank
from app.models.telemetry import HouseholdReading, Measurement, TankReading


def compute_water_balance(
    db: Session,
    *,
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
    zone_id: Optional[int] = None,
) -> dict[str, Any]:
    """
    Calculate consistent water accounting in liters and kiloliters.
    Explicitly tracks missing sensors and incomplete data so incomplete calculations
    are never presented as confirmed physical leakage.
    """
    end_dt = end_at or utc_now()
    start_dt = start_at or (end_dt - timedelta(hours=24))
    window_hours = max(0.01, (end_dt - start_dt).total_seconds() / 3600.0)

    tank_q = select(Tank).where(Tank.is_active.is_(True))
    if zone_id:
        tank_q = tank_q.where(Tank.zone_id == zone_id)
    tanks = db.scalars(tank_q).all()

    total_incoming_liters = 0.0
    total_outgoing_liters = 0.0
    storage_delta_liters = 0.0
    tanks_with_readings = 0

    for tank in tanks:
        t_readings = db.scalars(
            select(TankReading)
            .where(
                TankReading.tank_id == tank.id,
                TankReading.recorded_at >= start_dt,
                TankReading.recorded_at <= end_dt,
            )
            .order_by(TankReading.recorded_at.asc())
        ).all()
        if t_readings:
            tanks_with_readings += 1
            storage_delta_liters += float(t_readings[-1].volume_liters - t_readings[0].volume_liters)
            inlets = [r.inlet_flow_lpm for r in t_readings if r.inlet_flow_lpm is not None]
            outlets = [r.outlet_flow_lpm for r in t_readings if r.outlet_flow_lpm is not None]
            if inlets:
                total_incoming_liters += (sum(inlets) / len(inlets)) * window_hours * 60.0
            if outlets:
                total_outgoing_liters += (sum(outlets) / len(outlets)) * window_hours * 60.0

    # If no tank outlet telemetry exists for a zone, fall back to zone flow sensors
    flow_sensor_q = select(Sensor).where(Sensor.sensor_type == "flow", Sensor.is_active.is_(True))
    if zone_id:
        flow_sensor_q = flow_sensor_q.where(Sensor.zone_id == zone_id)
    flow_sensors = db.scalars(flow_sensor_q).all()
    if total_outgoing_liters == 0.0 and flow_sensors:
        for fs in flow_sensors:
            ms = db.scalars(
                select(Measurement).where(
                    Measurement.sensor_id == fs.id,
                    Measurement.recorded_at >= start_dt,
                    Measurement.recorded_at <= end_dt,
                )
            ).all()
            if ms:
                avg_lpm = sum(m.value for m in ms) / len(ms)
                total_outgoing_liters += avg_lpm * window_hours * 60.0

    # Household measured consumption
    meter_q = select(HouseholdMeter).join(Household, HouseholdMeter.household_id == Household.id)
    if zone_id:
        meter_q = meter_q.where(Household.zone_id == zone_id)
    meters = db.scalars(meter_q).all()
    meter_ids = [m.id for m in meters]

    measured_household_liters = 0.0
    meters_reporting = 0
    if meter_ids:
        for mid in meter_ids:
            h_rows = db.scalars(
                select(HouseholdReading).where(
                    HouseholdReading.meter_id == mid,
                    HouseholdReading.recorded_at >= start_dt,
                    HouseholdReading.recorded_at <= end_dt,
                )
            ).all()
            if h_rows:
                meters_reporting += 1
                measured_household_liters += sum(max(0.0, r.delta_liters) for r in h_rows)

    unaccounted_liters = total_outgoing_liters - measured_household_liters
    loss_pct = (
        round((unaccounted_liters / total_outgoing_liters) * 100.0, 2)
        if total_outgoing_liters > 0
        else None
    )

    missing_meters = len(meters) - meters_reporting
    disconnected_sensors = sum(1 for fs in flow_sensors if fs.health_status != "online")
    data_complete = bool(
        (tanks_with_readings > 0 or len(flow_sensors) > 0)
        and total_outgoing_liters > 0
        and len(meters) > 0
        and missing_meters == 0
        and disconnected_sensors == 0
    )

    uncertainty_reasons = []
    if len(tanks) == 0 and len(flow_sensors) == 0:
        uncertainty_reasons.append("No supply tanks or flow sensors registered in scope.")
    if total_outgoing_liters == 0:
        uncertainty_reasons.append("No outgoing flow telemetry recorded in selected window.")
    if len(meters) == 0:
        uncertainty_reasons.append("No household meters registered to measure end consumption.")
    elif missing_meters > 0:
        uncertainty_reasons.append(f"{missing_meters} of {len(meters)} registered household meter(s) have missing readings.")
    if disconnected_sensors > 0:
        uncertainty_reasons.append(f"{disconnected_sensors} flow sensor(s) are disconnected.")

    # Zone-level breakdown
    zones = db.scalars(select(Zone).where(Zone.is_active.is_(True))).all()
    zone_breakdown = []
    if not zone_id:
        for z in zones:
            zb = compute_water_balance(db, start_at=start_dt, end_at=end_dt, zone_id=z.id)
            zone_breakdown.append(
                {
                    "zone_id": z.id,
                    "zone_code": z.code,
                    "zone_name": z.name,
                    "outgoing_liters": zb["total_outgoing_liters"],
                    "consumed_liters": zb["measured_household_liters"],
                    "unaccounted_liters": zb["unaccounted_for_water_liters"],
                    "estimated_loss_pct": zb["estimated_loss_pct"],
                    "data_complete": zb["data_complete"],
                }
            )

    return {
        "window_start": start_dt.isoformat(),
        "window_end": end_dt.isoformat(),
        "zone_id": zone_id,
        "total_incoming_liters": round(total_incoming_liters, 2),
        "tank_storage_delta_liters": round(storage_delta_liters, 2),
        "total_outgoing_liters": round(total_outgoing_liters, 2),
        "measured_household_liters": round(measured_household_liters, 2),
        "unaccounted_for_water_liters": round(unaccounted_liters, 2),
        "estimated_loss_pct": loss_pct,
        "data_complete": data_complete,
        "missing_meters_count": missing_meters,
        "disconnected_sensors_count": disconnected_sensors,
        "uncertainty_note": (
            "All supply and household meters reported cleanly."
            if data_complete
            else "Incomplete dataset — do not treat unaccounted water as confirmed physical leakage. " + " ".join(uncertainty_reasons)
        ),
        "zone_breakdown": zone_breakdown,
    }
