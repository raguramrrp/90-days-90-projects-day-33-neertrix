from fastapi.testclient import TestClient

from app.models.infrastructure import Device, Pump, Tank


def test_tank_and_motor_automation_workflow(client: TestClient, admin_headers: dict[str, str], test_db):
    db, SessionLocal = test_db

    # Register tank + PLC pump controller
    with SessionLocal() as s:
        tank = Tank(
            tank_code="T-TEST-01",
            name="Test OHT",
            latitude=8.722,
            longitude=77.741,
            capacity_liters=100000.0,
            auto_fill_start_pct=30.0,
            auto_fill_stop_pct=85.0,
            max_safe_pct=95.0,
            auto_control_enabled=True,
            overflow_protection_enabled=True,
        )
        s.add(tank)
        s.flush()
        pump = Pump(
            pump_code="P-TEST-01",
            name="Test Feeder Pump",
            tank_id=tank.id,
            latitude=8.721,
            longitude=77.740,
            confirmed_state="stopped",
            connectivity_status="online",
            restart_delay_seconds=60,
            min_run_minutes=0,
        )
        s.add(pump)
        s.flush()
        s.add(
            Device(
                device_uid="DEV-P-TEST-01",
                name="Test Pump Controller",
                category="pump_controller",
                protocol="plc_gateway",
                assigned_asset_type="pump",
                assigned_asset_id=pump.id,
                health_status="online",
            )
        )
        s.commit()
        tank_id = tank.id
        pump_id = pump.id

    # Step 2-7: Push low tank level reading (25% <= 30% auto_fill_start_pct) -> triggers auto start -> confirmed!
    tel = client.post(
        f"/api/v1/tanks/{tank_id}/telemetry",
        headers=admin_headers,
        json={"level_pct": 25.0, "inlet_flow_lpm": 320.0, "outlet_flow_lpm": 120.0},
    )
    assert tel.status_code == 200
    tel_body = tel.json()
    assert tel_body["volume_liters"] == 25000.0
    assert tel_body["automation_action"] == "auto_start:P-TEST-01"

    pumps = client.get("/api/v1/pumps", headers=admin_headers).json()
    assert pumps[0]["confirmed_state"] == "running"

    # Push high tank level reading (96% >= 95% max_safe_pct) -> overflow protection stops pump
    tel_high = client.post(
        f"/api/v1/tanks/{tank_id}/telemetry",
        headers=admin_headers,
        json={"level_pct": 96.0, "inlet_flow_lpm": 320.0, "outlet_flow_lpm": 50.0},
    )
    assert tel_high.status_code == 200
    assert tel_high.json()["automation_action"] == "auto_stop:P-TEST-01"

    # Attempting manual start while overflow protection active MUST fail with 409
    blocked = client.post(
        f"/api/v1/pumps/{pump_id}/operate",
        headers=admin_headers,
        json={"action": "start", "confirm": True},
    )
    assert blocked.status_code == 409

    # Audit log recorded motor start & stop confirmations
    logs = client.get("/api/v1/audit-logs?category=motor_operation", headers=admin_headers).json()
    assert len(logs) >= 2
    assert any(entry["outcome"] == "confirmed" for entry in logs)


def test_disconnected_real_pump_cannot_be_falsely_controlled(client: TestClient, admin_headers: dict[str, str]):
    r = client.post(
        "/api/v1/pumps",
        headers=admin_headers,
        json={
            "pump_code": "REAL-P-01",
            "name": "Real Field Pump",
            "latitude": 8.72,
            "longitude": 77.74,
        },
    )
    assert r.status_code == 201
    pid = r.json()["id"]

    res = client.post(
        f"/api/v1/pumps/{pid}/operate",
        headers=admin_headers,
        json={"action": "start", "confirm": True},
    )
    assert res.status_code == 409
    assert "disconnected" in res.json()["error"]["message"].lower()
