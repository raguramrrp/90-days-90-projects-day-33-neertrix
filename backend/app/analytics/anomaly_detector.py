import uuid
from datetime import timedelta
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import utc_now
from app.models.household import HouseholdMeter
from app.models.infrastructure import Pipeline, Sensor, Tank
from app.models.intelligence import Anomaly
from app.models.telemetry import HouseholdReading, Measurement, TankReading
from app.services.notification_service import create_alert_and_notify


def _create_anomaly_if_new(
    db: Session,
    *,
    anomaly_type: str,
    asset_type: str,
    asset_id: int,
    asset_label: str,
    zone_id: int | None,
    severity: str,
    score: float | None,
    evidence: dict[str, Any],
    explanation: str,
) -> Anomaly | None:
    recent_cutoff = utc_now() - timedelta(minutes=15)
    existing = db.scalar(
        select(Anomaly).where(
            Anomaly.asset_type == asset_type,
            Anomaly.asset_id == asset_id,
            Anomaly.anomaly_type == anomaly_type,
            Anomaly.status.in_(["open", "investigating"]),
            Anomaly.detected_at >= recent_cutoff,
        )
    )
    if existing:
        return None

    now = utc_now()
    code = f"ANM-{now.strftime('%Y%m%d%H%M')}-{uuid.uuid4().hex[:5].upper()}"
    anomaly = Anomaly(
        anomaly_code=code,
        detected_at=now,
        anomaly_type=anomaly_type,
        asset_type=asset_type,
        asset_id=asset_id,
        asset_label=asset_label,
        zone_id=zone_id,
        severity=severity,
        anomaly_score=round(float(score), 4) if score is not None else None,
        evidence=evidence,
        explanation=explanation,
        status="open",
    )
    db.add(anomaly)
    db.flush()

    create_alert_and_notify(
        db,
        category=anomaly_type,
        severity="critical" if severity == "critical" else ("high" if severity == "high" else "warning"),
        title=f"Attention: {anomaly_type.replace('_', ' ').title()} on {asset_label}",
        description=explanation,
        asset_type=asset_type,
        asset_id=asset_id,
        asset_label=asset_label,
        zone_id=zone_id,
        supporting_measurements=evidence,
    )
    return anomaly


def run_anomaly_detection_scan(db: Session) -> dict[str, Any]:
    """
    Analyze recorded pressure, flow, tank-level, and household consumption telemetry
    using statistical thresholds and multivariate outlier scoring.
    Outputs explainable evidence without fabricating accuracy claims.
    """
    created: list[dict[str, Any]] = []
    sensors = db.scalars(select(Sensor).where(Sensor.is_active.is_(True))).all()

    for sensor in sensors:
        rows = db.scalars(
            select(Measurement)
            .where(Measurement.sensor_id == sensor.id)
            .order_by(Measurement.recorded_at.desc())
            .limit(60)
        ).all()
        if not rows:
            continue
        rows_chrono = list(reversed(rows))
        values = np.array([r.value for r in rows_chrono], dtype=float)
        latest = float(values[-1])
        pipe = db.get(Pipeline, sensor.pipeline_id) if sensor.pipeline_id else None
        asset_type = "pipeline" if pipe else "sensor"
        asset_id = pipe.id if pipe else sensor.id
        asset_label = f"{pipe.name} ({pipe.segment_code})" if pipe else f"{sensor.name} ({sensor.sensor_code})"

        # 1. Pipeline boundary pressure checks (sudden drop -> suspected burst/leak, high -> overpressure)
        if sensor.sensor_type == "pressure" and pipe:
            if latest < pipe.min_pressure_bar * 0.65:
                anm = _create_anomaly_if_new(
                    db,
                    anomaly_type="suspected_burst" if latest < pipe.min_pressure_bar * 0.45 else "suspected_leak",
                    asset_type=asset_type,
                    asset_id=asset_id,
                    asset_label=asset_label,
                    zone_id=sensor.zone_id,
                    severity="critical" if latest < pipe.min_pressure_bar * 0.45 else "high",
                    score=min(1.0, abs(pipe.expected_pressure_bar - latest) / max(pipe.expected_pressure_bar, 0.1)),
                    evidence={
                        "latest_pressure_bar": latest,
                        "expected_pressure_bar": pipe.expected_pressure_bar,
                        "min_permitted_bar": pipe.min_pressure_bar,
                        "sensor_code": sensor.sensor_code,
                    },
                    explanation=(
                        f"Pressure dropped to {latest:.2f} bar below safe operating minimum ({pipe.min_pressure_bar:.2f} bar). "
                        "Suspected leakage or main line burst — field verification required before confirming."
                    ),
                )
                if anm:
                    created.append({"anomaly_code": anm.anomaly_code, "type": anm.anomaly_type})
            elif latest > pipe.max_pressure_bar:
                anm = _create_anomaly_if_new(
                    db,
                    anomaly_type="abnormal_pressure",
                    asset_type=asset_type,
                    asset_id=asset_id,
                    asset_label=asset_label,
                    zone_id=sensor.zone_id,
                    severity="high",
                    score=min(1.0, (latest - pipe.max_pressure_bar) / max(pipe.max_pressure_bar, 0.1)),
                    evidence={
                        "latest_pressure_bar": latest,
                        "max_permitted_bar": pipe.max_pressure_bar,
                        "sensor_code": sensor.sensor_code,
                    },
                    explanation=f"Measured pressure ({latest:.2f} bar) exceeded pipeline maximum ({pipe.max_pressure_bar:.2f} bar).",
                )
                if anm:
                    created.append({"anomaly_code": anm.anomaly_code, "type": anm.anomaly_type})

        # 2. Statistical Z-score + IsolationForest multivariate outlier check on history
        if len(values) >= 8:
            baseline = values[:-1]
            mean = float(np.mean(baseline))
            std = float(np.std(baseline))
            z_score = abs(latest - mean) / std if std > 1e-6 else (abs(latest - mean) if abs(latest - mean) > 0.5 else 0.0)
            deltas = np.diff(values, prepend=values[0])

            iso_outlier = False
            iso_score = None
            if len(values) >= 12 and std > 1e-6:
                features = np.column_stack([values, deltas])
                clf = IsolationForest(contamination=0.1, random_state=42)
                preds = clf.fit_predict(features)
                scores = -clf.score_samples(features)
                iso_outlier = bool(preds[-1] == -1)
                iso_score = float(scores[-1])

            if z_score >= 2.8 or (iso_outlier and z_score >= 2.0):
                atype = "abnormal_pressure" if sensor.sensor_type == "pressure" else "unexpected_flow"
                sev = "high" if z_score >= 3.5 else "medium"
                anm = _create_anomaly_if_new(
                    db,
                    anomaly_type=atype,
                    asset_type=asset_type,
                    asset_id=asset_id,
                    asset_label=asset_label,
                    zone_id=sensor.zone_id,
                    severity=sev,
                    score=iso_score or min(1.0, z_score / 5.0),
                    evidence={
                        "latest_value": latest,
                        "unit": sensor.unit,
                        "baseline_mean": round(mean, 3),
                        "baseline_std": round(std, 3),
                        "z_score": round(z_score, 2),
                        "reading_count": len(values),
                    },
                    explanation=(
                        f"{sensor.sensor_type.title()} reading ({latest:.2f} {sensor.unit}) deviated significantly "
                        f"from recent baseline ({mean:.2f} ± {std:.2f} {sensor.unit}, z={z_score:.2f})."
                    ),
                )
                if anm:
                    created.append({"anomaly_code": anm.anomaly_code, "type": anm.anomaly_type})

    # 3. Tank inlet/outlet imbalance & unusual filling behavior
    tanks = db.scalars(select(Tank).where(Tank.is_active.is_(True))).all()
    for tank in tanks:
        if tank.inlet_flow_lpm is not None and tank.outlet_flow_lpm is not None:
            t_rows = db.scalars(
                select(TankReading)
                .where(TankReading.tank_id == tank.id)
                .order_by(TankReading.recorded_at.desc())
                .limit(6)
            ).all()
            if len(t_rows) >= 2:
                newest, prev = t_rows[0], t_rows[1]
                net_flow = (tank.inlet_flow_lpm or 0.0) - (tank.outlet_flow_lpm or 0.0)
                vol_change = newest.volume_liters - prev.volume_liters
                # Flag if net inflow is strongly positive while tank volume dropped sharply
                if net_flow > 30.0 and vol_change < -500.0:
                    anm = _create_anomaly_if_new(
                        db,
                        anomaly_type="unusual_tank_fill",
                        asset_type="tank",
                        asset_id=tank.id,
                        asset_label=f"{tank.name} ({tank.tank_code})",
                        zone_id=tank.zone_id,
                        severity="high",
                        score=0.85,
                        evidence={
                            "inlet_flow_lpm": tank.inlet_flow_lpm,
                            "outlet_flow_lpm": tank.outlet_flow_lpm,
                            "volume_change_liters": round(vol_change, 2),
                        },
                        explanation=(
                            f"Tank volume dropped by {abs(vol_change):.0f} L despite net positive inflow ({net_flow:.1f} L/min). "
                            "Check level sensor calibration or tank outlet bypass."
                        ),
                    )
                    if anm:
                        created.append({"anomaly_code": anm.anomaly_code, "type": anm.anomaly_type})

    # 4. Household meter sudden consumption spikes or negative/fault readings
    meters = db.scalars(select(HouseholdMeter).where(HouseholdMeter.is_active.is_(True))).all()
    for meter in meters:
        h_rows = db.scalars(
            select(HouseholdReading)
            .where(HouseholdReading.meter_id == meter.id)
            .order_by(HouseholdReading.recorded_at.desc())
            .limit(20)
        ).all()
        if len(h_rows) < 4:
            continue
        deltas = np.array([r.delta_liters for r in reversed(h_rows)], dtype=float)
        latest_delta = float(deltas[-1])
        if latest_delta < 0:
            anm = _create_anomaly_if_new(
                db,
                anomaly_type="meter_fault",
                asset_type="household_meter",
                asset_id=meter.id,
                asset_label=f"Meter {meter.meter_id}",
                zone_id=None,
                severity="medium",
                score=0.9,
                evidence={"meter_id": meter.meter_id, "delta_liters": latest_delta},
                explanation=f"Meter {meter.meter_id} recorded negative consumption delta ({latest_delta:.1f} L), indicating possible meter rollback or sensor fault.",
            )
            if anm:
                created.append({"anomaly_code": anm.anomaly_code, "type": anm.anomaly_type})
            continue

        baseline = deltas[:-1]
        mean_d = float(np.mean(baseline))
        std_d = float(np.std(baseline))
        if mean_d > 0 and latest_delta > max(mean_d * 3.0, mean_d + 3.0 * std_d) and latest_delta > 250.0:
            anm = _create_anomaly_if_new(
                db,
                anomaly_type="sudden_consumption",
                asset_type="household_meter",
                asset_id=meter.id,
                asset_label=f"Meter {meter.meter_id}",
                zone_id=None,
                severity="medium",
                score=min(1.0, latest_delta / max(mean_d * 4.0, 1.0)),
                evidence={
                    "meter_id": meter.meter_id,
                    "latest_delta_liters": round(latest_delta, 2),
                    "baseline_mean_liters": round(mean_d, 2),
                },
                explanation=(
                    f"Sudden consumption spike ({latest_delta:.1f} L vs typical {mean_d:.1f} L) on meter {meter.meter_id}. "
                    "Possible post-meter leakage or continuous tap open."
                ),
            )
            if anm:
                created.append({"anomaly_code": anm.anomaly_code, "type": anm.anomaly_type})

    db.commit()
    return {"scanned_sensors": len(sensors), "scanned_tanks": len(tanks), "scanned_meters": len(meters), "anomalies_created": created}
