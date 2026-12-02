from datetime import date, time

from fastapi.testclient import TestClient

from app.automation.scheduling import schedule_applies_on_date
from app.models.geography import Locality, Zone
from app.models.infrastructure import Tank
from app.models.operations import DistributionSchedule


def test_odd_even_scheduling_and_conflict_detection(client: TestClient, admin_headers: dict[str, str], test_db):
    _db, SessionLocal = test_db
    with SessionLocal() as s:
        loc = s.query(Locality).first()
        z1 = Zone(locality_id=loc.id, code="SCH-Z1", name="North Area", target_pressure_min_bar=1.5, target_pressure_max_bar=3.5)
        tank = Tank(
            tank_code="SCH-T1", name="Schedule Tank", latitude=8.72, longitude=77.74,
            capacity_liters=80000.0, current_level_pct=65.0, current_volume_liters=52000.0,
        )
        s.add_all([z1, tank])
        s.flush()
        s.commit()
        z1_id, t_id = z1.id, tank.id

    odd_sched = DistributionSchedule(
        schedule_code="S-ODD", name="Odd Rule", zone_id=z1_id, source_tank_id=t_id,
        recurrence_type="odd_date", supply_start_time=time(6, 0), supply_end_time=time(8, 0),
    )
    even_sched = DistributionSchedule(
        schedule_code="S-EVEN", name="Even Rule", zone_id=z1_id, source_tank_id=t_id,
        recurrence_type="even_date", supply_start_time=time(6, 0), supply_end_time=time(8, 0),
    )
    assert schedule_applies_on_date(odd_sched, date(2026, 12, 1)) is True
    assert schedule_applies_on_date(odd_sched, date(2026, 12, 2)) is False
    assert schedule_applies_on_date(even_sched, date(2026, 12, 2)) is True

    # Create odd-date schedule via API
    r1 = client.post(
        "/api/v1/schedules",
        headers=admin_headers,
        json={
            "schedule_code": "API-ODD",
            "name": "Morning Odd Supply",
            "zone_id": z1_id,
            "source_tank_id": t_id,
            "recurrence_type": "odd_date",
            "supply_start_time": "06:00:00",
            "supply_end_time": "08:00:00",
            "target_pressure_bar": 2.5,
        },
    )
    assert r1.status_code == 201

    # Non-conflicting even-date schedule at same time succeeds!
    r2 = client.post(
        "/api/v1/schedules",
        headers=admin_headers,
        json={
            "schedule_code": "API-EVEN",
            "name": "Morning Even Supply",
            "zone_id": z1_id,
            "source_tank_id": t_id,
            "recurrence_type": "even_date",
            "supply_start_time": "06:00:00",
            "supply_end_time": "08:00:00",
            "target_pressure_bar": 2.5,
        },
    )
    assert r2.status_code == 201

    # Conflicting daily schedule on same zone & overlapping window MUST be rejected (409)
    r3 = client.post(
        "/api/v1/schedules",
        headers=admin_headers,
        json={
            "schedule_code": "API-CONFLICT",
            "name": "Conflicting Daily Supply",
            "zone_id": z1_id,
            "source_tank_id": t_id,
            "recurrence_type": "daily",
            "supply_start_time": "07:00:00",
            "supply_end_time": "09:00:00",
            "target_pressure_bar": 2.5,
        },
    )
    assert r3.status_code == 409

    cal = client.get("/api/v1/schedules/calendar?days=4", headers=admin_headers)
    assert cal.status_code == 200
    assert len(cal.json()) >= 2
    assert cal.json()[0]["timezone"] == "Asia/Kolkata"
