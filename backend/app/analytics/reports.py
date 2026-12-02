import csv
import io
import math
from datetime import timedelta
from typing import Any, Optional

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.water_balance import compute_water_balance
from app.core.config import to_ist, utc_now
from app.models.commands import Command
from app.models.complaints import Complaint
from app.models.geography import Zone
from app.models.household import Household, HouseholdMeter
from app.models.infrastructure import Pipeline, Pump, Sensor, Tank
from app.models.intelligence import Anomaly
from app.models.operations import DistributionSchedule
from app.models.telemetry import HouseholdReading, Measurement, TankReading


def build_analytics_summary(
    db: Session,
    *,
    days: int = 7,
    zone_id: Optional[int] = None,
) -> dict[str, Any]:
    end_dt = utc_now()
    start_dt = end_dt - timedelta(days=days)

    zones = db.scalars(select(Zone).where(Zone.is_active.is_(True))).all()
    zone_map = {z.id: z.name for z in zones}
    water_balance = compute_water_balance(db, start_at=start_dt, end_at=end_dt, zone_id=zone_id)

    # Tank level history
    tank_readings = db.scalars(
        select(TankReading).where(TankReading.recorded_at >= start_dt).order_by(TankReading.recorded_at.asc())
    ).all()
    tanks = {t.id: t for t in db.scalars(select(Tank)).all()}
    tank_series: dict[str, dict[str, list]] = {}
    for tr in tank_readings:
        t = tanks.get(tr.tank_id)
        if not t or (zone_id and t.zone_id != zone_id):
            continue
        bucket = tank_series.setdefault(t.name, {"x": [], "y": []})
        bucket["x"].append(to_ist(tr.recorded_at).strftime("%Y-%m-%d %H:%M"))
        bucket["y"].append(tr.level_pct)

    # Flow & pressure history
    m_q = select(Measurement).where(Measurement.recorded_at >= start_dt).order_by(Measurement.recorded_at.asc())
    if zone_id:
        m_q = m_q.where(Measurement.zone_id == zone_id)
    measurements = db.scalars(m_q).all()
    pressure_series = {"x": [], "y": []}
    flow_series = {"x": [], "y": []}
    if measurements:
        df_m = pd.DataFrame(
            [
                {
                    "ts": to_ist(m.recorded_at).strftime("%Y-%m-%d %H:00"),
                    "type": m.metric_type,
                    "val": m.value,
                }
                for m in measurements
            ]
        )
        p_df = df_m[df_m["type"] == "pressure"].groupby("ts", as_index=False)["val"].mean()
        f_df = df_m[df_m["type"] == "flow"].groupby("ts", as_index=False)["val"].mean()
        pressure_series = {"x": p_df["ts"].tolist(), "y": [round(float(v), 2) for v in p_df["val"]]}
        flow_series = {"x": f_df["ts"].tolist(), "y": [round(float(v), 2) for v in f_df["val"]]}

    # Household consumption trends by day + street averages (aggregated, zero PII)
    h_q = (
        select(HouseholdReading, Household)
        .join(HouseholdMeter, HouseholdReading.meter_id == HouseholdMeter.id)
        .join(Household, HouseholdMeter.household_id == Household.id)
        .where(HouseholdReading.recorded_at >= start_dt)
    )
    if zone_id:
        h_q = h_q.where(Household.zone_id == zone_id)
    h_rows = db.execute(h_q).all()

    consumption_series = {"x": [], "y_kl": []}
    street_usage: list[dict[str, Any]] = []
    avg_water_per_street_liters = 0.0
    total_consumed_liters = 0.0

    if h_rows:
        df_h = pd.DataFrame(
            [
                {
                    "day": to_ist(hr.recorded_at).strftime("%Y-%m-%d"),
                    "street": hh.street_name,
                    "zone_name": zone_map.get(hh.zone_id, f"Zone #{hh.zone_id}"),
                    "meter_id": hr.meter_id,
                    "liters": max(0.0, hr.delta_liters),
                }
                for hr, hh in h_rows
            ]
        )
        total_consumed_liters = float(df_h["liters"].sum())
        grouped_day = df_h.groupby("day", as_index=False)["liters"].sum().sort_values("day")
        consumption_series = {
            "x": grouped_day["day"].tolist(),
            "y_kl": [round(float(v) / 1000.0, 3) for v in grouped_day["liters"]],
        }

        grouped_st = (
            df_h.groupby(["street", "zone_name"], as_index=False)
            .agg(total_liters=("liters", "sum"), avg_per_reading=("liters", "mean"), active_meters=("meter_id", "nunique"))
            .sort_values("total_liters", ascending=False)
        )
        for _, row in grouped_st.iterrows():
            avg_daily_st = float(row["total_liters"]) / max(1, days)
            street_usage.append(
                {
                    "street_name": row["street"],
                    "zone_name": row["zone_name"],
                    "total_liters": round(float(row["total_liters"]), 1),
                    "avg_daily_liters": round(avg_daily_st, 1),
                    "avg_per_meter_liters": round(float(row["total_liters"]) / max(1, int(row["active_meters"])), 1),
                    "active_meters": int(row["active_meters"]),
                }
            )
        if street_usage:
            avg_water_per_street_liters = round(
                sum(s["total_liters"] for s in street_usage) / len(street_usage), 1
            )

    # Pipeline water speed (velocity m/s) and line pressure
    pipes_q = select(Pipeline).where(Pipeline.is_active.is_(True))
    if zone_id:
        pipes_q = pipes_q.where(Pipeline.zone_id == zone_id)
    pipes = db.scalars(pipes_q).all()
    sensors = db.scalars(select(Sensor).where(Sensor.is_active.is_(True))).all()
    sensors_by_pipe: dict[int, list[Sensor]] = {}
    for s in sensors:
        if s.pipeline_id:
            sensors_by_pipe.setdefault(s.pipeline_id, []).append(s)

    pipeline_hydraulics: list[dict[str, Any]] = []
    velocities: list[float] = []
    pressures: list[float] = []

    for p in pipes:
        ps = sensors_by_pipe.get(p.id, [])
        p_meas = [m for m in measurements if m.pipeline_id == p.id]
        flow_vals = [m.value for m in p_meas if m.metric_type == "flow"]
        press_vals = [m.value for m in p_meas if m.metric_type == "pressure"]
        if not flow_vals:
            flow_vals = [s.latest_value for s in ps if s.sensor_type == "flow" and s.latest_value is not None]
        if not press_vals:
            press_vals = [s.latest_value for s in ps if s.sensor_type == "pressure" and s.latest_value is not None]
        flow_lpm = round(sum(flow_vals) / len(flow_vals), 1) if flow_vals else None
        pressure_bar = round(sum(press_vals) / len(press_vals), 2) if press_vals else None
        velocity_mps = None
        if flow_lpm is not None and p.diameter_mm > 0:
            area_m2 = math.pi * ((p.diameter_mm / 1000.0) / 2.0) ** 2
            flow_m3s = (flow_lpm / 1000.0) / 60.0
            velocity_mps = round(flow_m3s / area_m2, 3)
            velocities.append(velocity_mps)
        if pressure_bar is not None:
            pressures.append(pressure_bar)
        pipeline_hydraulics.append(
            {
                "segment_code": p.segment_code,
                "name": p.name,
                "pipeline_role": p.pipeline_role,
                "diameter_mm": p.diameter_mm,
                "flow_lpm": flow_lpm,
                "water_speed_mps": velocity_mps,
                "pressure_bar": pressure_bar,
                "status": p.operational_status,
            }
        )

    # Complaint trends
    c_q = select(Complaint).where(Complaint.submitted_at >= start_dt)
    if zone_id:
        c_q = c_q.where(Complaint.zone_id == zone_id)
    complaints = db.scalars(c_q).all()
    complaint_by_category: dict[str, int] = {}
    for c in complaints:
        complaint_by_category[c.category] = complaint_by_category.get(c.category, 0) + 1

    pumps = db.scalars(select(Pump).where(Pump.is_active.is_(True))).all()
    commands = db.scalars(select(Command).where(Command.created_at >= start_dt)).all()
    anomalies = db.scalars(select(Anomaly).where(Anomaly.detected_at >= start_dt)).all()
    schedules = db.scalars(select(DistributionSchedule).where(DistributionSchedule.is_active.is_(True))).all()

    online_sensors = sum(1 for s in sensors if s.health_status == "online")
    availability_pct = round((online_sensors / len(sensors)) * 100.0, 1) if sensors else None

    return {
        "period_days": days,
        "zone_id": zone_id,
        "timezone": "Asia/Kolkata",
        "generated_at_ist": to_ist(utc_now()).isoformat(),
        "water_balance": water_balance,
        "street_consumption": street_usage,
        "pipeline_hydraulics": pipeline_hydraulics,
        "charts": {
            "tank_level_history": tank_series,
            "pressure_history": pressure_series,
            "flow_history": flow_series,
            "household_consumption_daily": consumption_series,
            "complaints_by_category": complaint_by_category,
        },
        "operational_kpis": {
            "zones_count": len(zones),
            "sensors_total": len(sensors),
            "sensors_online": online_sensors,
            "equipment_availability_pct": availability_pct,
            "pumps_total": len(pumps),
            "pumps_running": sum(1 for p in pumps if p.confirmed_state == "running"),
            "total_consumed_liters": round(total_consumed_liters, 1),
            "avg_water_per_street_liters": avg_water_per_street_liters,
            "avg_network_pressure_bar": round(sum(pressures) / len(pressures), 2) if pressures else None,
            "avg_water_speed_mps": round(sum(velocities) / len(velocities), 3) if velocities else None,
            "valve_and_pump_commands_count": len(commands),
            "anomalies_count": len(anomalies),
            "complaints_count": len(complaints),
            "active_schedules_count": len(schedules),
        },
        "dataset_completeness": {
            "has_telemetry": len(measurements) > 0 or len(tank_readings) > 0,
            "has_household_readings": len(h_rows) > 0,
            "note": water_balance["uncertainty_note"],
        },
    }


def export_analytics_csv(db: Session, *, days: int = 7, zone_id: Optional[int] = None) -> bytes:
    summary = build_analytics_summary(db, days=days, zone_id=zone_id)
    wb = summary["water_balance"]
    kpis = summary["operational_kpis"]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["NEERTRIX Operational Analytics Export", "Timezone: Asia/Kolkata", f"Generated: {summary['generated_at_ist']}"])
    writer.writerow([])
    writer.writerow(["Metric", "Value", "Notes"])
    writer.writerow(["Period (Days)", days, ""])
    writer.writerow(["Total Incoming Water (L)", wb["total_incoming_liters"], ""])
    writer.writerow(["Total Outgoing Water (L)", wb["total_outgoing_liters"], ""])
    writer.writerow(["Measured Household Consumption (L)", wb["measured_household_liters"], "Aggregated (PII excluded)"])
    writer.writerow(["Average Water Used per Street (L)", kpis["avg_water_per_street_liters"], ""])
    writer.writerow(["Average Network Pressure (bar)", kpis["avg_network_pressure_bar"] or "Unavailable", ""])
    writer.writerow(["Average Water Speed (m/s)", kpis["avg_water_speed_mps"] or "Unavailable", ""])
    writer.writerow(["Sensors Online / Total", f"{kpis['sensors_online']} / {kpis['sensors_total']}", ""])
    writer.writerow([])
    writer.writerow(["Street Consumption Breakdown"])
    writer.writerow(["Street", "Zone", "Total Consumed (L)", "Avg Daily (L)", "Avg Per Meter (L)", "Meters"])
    for st in summary["street_consumption"]:
        writer.writerow([st["street_name"], st["zone_name"], st["total_liters"], st["avg_daily_liters"], st["avg_per_meter_liters"], st["active_meters"]])
    writer.writerow([])
    writer.writerow(["Pipeline Pressure & Speed"])
    writer.writerow(["Segment", "Name", "Role", "Diameter (mm)", "Flow (L/min)", "Water Speed (m/s)", "Pressure (bar)", "Status"])
    for ph in summary["pipeline_hydraulics"]:
        writer.writerow([ph["segment_code"], ph["name"], ph["pipeline_role"], ph["diameter_mm"], ph["flow_lpm"], ph["water_speed_mps"], ph["pressure_bar"], ph["status"]])
    return buf.getvalue().encode("utf-8")


def export_analytics_pdf(db: Session, *, days: int = 7, zone_id: Optional[int] = None) -> bytes:
    summary = build_analytics_summary(db, days=days, zone_id=zone_id)
    wb = summary["water_balance"]
    kpis = summary["operational_kpis"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="NEERTRIX Water Distribution Analytics Report")
    styles = getSampleStyleSheet()
    story = [
        Paragraph("NEERTRIX — Water Distribution Operational Report", styles["Title"]),
        Paragraph("Jurisdiction: Tirunelveli Corporation / Palayamkottai / Shanthi Nagar", styles["Normal"]),
        Paragraph(f"Report Window: Last {days} days | Generated (Asia/Kolkata): {summary['generated_at_ist']}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Hydraulics, Street Consumption & Water Accounting", styles["Heading2"]),
    ]

    table_data = [
        ["Metric", "Recorded Value"],
        ["Total Outgoing Distribution", f"{wb['total_outgoing_liters']:.2f} L"],
        ["Measured Household Consumption", f"{wb['measured_household_liters']:.2f} L"],
        ["Average Water Used per Street", f"{kpis['avg_water_per_street_liters']:.1f} L"],
        ["Average Network Pressure", f"{kpis['avg_network_pressure_bar']} bar" if kpis["avg_network_pressure_bar"] else "Unavailable"],
        ["Average Water Speed", f"{kpis['avg_water_speed_mps']} m/s" if kpis["avg_water_speed_mps"] else "Unavailable"],
        ["Sensors Online", f"{kpis['sensors_online']} / {kpis['sensors_total']}"],
        ["Active Motors Running", f"{kpis['pumps_running']} / {kpis['pumps_total']}"],
        ["Open / Recorded Complaints", str(kpis["complaints_count"])],
    ]
    tbl = Table(table_data, colWidths=[230, 220])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E4D7B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 12))
    doc.build(story)
    return buf.getvalue()
