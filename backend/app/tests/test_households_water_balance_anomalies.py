from fastapi.testclient import TestClient

from app.models.geography import Locality, Zone
from app.models.infrastructure import Pipeline, Sensor


def test_household_usage_anomaly_water_balance_complaints_and_exports(
    client: TestClient, admin_headers: dict[str, str], test_db
):
    _db, SessionLocal = test_db
    with SessionLocal() as s:
        loc = s.query(Locality).first()
        z = Zone(locality_id=loc.id, code="HH-Z1", name="Main Road Zone")
        s.add(z)
        s.flush()
        pipe = Pipeline(
            segment_code="P-ANM-1", name="Main Road Pipe", zone_id=z.id,
            length_meters=200.0, diameter_mm=150.0, expected_pressure_bar=2.6,
            min_pressure_bar=1.8, max_pressure_bar=4.0,
        )
        s.add(pipe)
        s.flush()
        sens = Sensor(
            sensor_code="PS-ANM-1", name="Main Road Pressure", sensor_type="pressure", unit="bar",
            zone_id=z.id, pipeline_id=pipe.id, latitude=8.72, longitude=77.74,
        )
        s.add(sens)
        s.commit()
        zid = z.id

    # Workflow 3: Register household meter & ingest normal + sudden spike readings
    hh = client.post(
        "/api/v1/households",
        headers=admin_headers,
        json={
            "household_ref": "HH-SN-101",
            "zone_id": zid,
            "street_name": "Main Road",
            "meter_id": "MTR-101",
        },
    )
    assert hh.status_code == 201

    for val in [1000.0, 1200.0, 1410.0, 1600.0, 5000.0]:
        r = client.post(
            "/api/v1/households/meters/MTR-101/readings",
            headers=admin_headers,
            json={"cumulative_liters": val, "flow_rate_lpm": 4.0},
        )
        assert r.status_code == 200

    summary = client.get("/api/v1/households/summary", headers=admin_headers).json()
    assert summary["monthly_consumption_liters"] == 4000.0
    assert len(summary["zone_aggregates"]) == 1

    # Push low pressure burst suspicion measurement and run anomaly scan
    ing = client.post(
        "/api/v1/devices/telemetry/ingest",
        headers=admin_headers,
        json={"sensor_code": "PS-ANM-1", "metric_type": "pressure", "value": 0.6},
    )
    assert ing.status_code == 200

    scan = client.post("/api/v1/anomalies/scan", headers=admin_headers)
    assert scan.status_code == 200
    assert len(scan.json()["anomalies_created"]) >= 1

    alerts = client.get("/api/v1/alerts", headers=admin_headers).json()
    assert len(alerts) >= 1

    # Water balance handles missing supply telemetry honestly
    wb = client.get("/api/v1/water-balance", headers=admin_headers).json()
    assert wb["measured_household_liters"] == 4000.0
    assert wb["data_complete"] is False

    # Complaint lifecycle
    c = client.post(
        "/api/v1/complaints",
        headers=admin_headers,
        json={
            "zone_id": zid,
            "area_name": "Shanthi Nagar",
            "street_name": "Main Road",
            "category": "low_water_pressure",
            "priority": "high",
            "description": "Low water pressure since morning.",
            "latitude": 8.72,
            "longitude": 77.74,
        },
    )
    assert c.status_code == 201
    cid = c.json()["id"]
    assert client.patch(f"/api/v1/complaints/{cid}", headers=admin_headers, json={"status": "resolved", "resolution_notes": "Valve cleared"}).status_code == 200
    assert client.get("/api/v1/complaints/summary", headers=admin_headers).json()["total_complaints"] == 1

    # CSV and PDF exports
    csv_res = client.get("/api/v1/analytics/export/csv", headers=admin_headers)
    assert csv_res.status_code == 200
    assert "NEERTRIX Operational Analytics Export" in csv_res.text

    pdf_res = client.get("/api/v1/analytics/export/pdf", headers=admin_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")
