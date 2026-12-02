from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.config import utc_now
from app.devices.command_service import sweep_timed_out_commands
from app.models.commands import Command
from app.models.geography import Locality, Zone
from app.models.infrastructure import Device, Junction, Pipeline, Sensor, Tank, Valve


def test_valve_safety_rerouting_and_commands(client: TestClient, admin_headers: dict[str, str], test_db):
    _db, SessionLocal = test_db

    with SessionLocal() as s:
        loc = s.query(Locality).first()
        z1 = Zone(locality_id=loc.id, code="Z-1", name="Zone One", operational_status="active")
        z2 = Zone(locality_id=loc.id, code="Z-2", name="Zone Two", operational_status="inactive")
        s.add_all([z1, z2])
        s.flush()

        tank = Tank(
            tank_code="TNK-R1", name="Reroute Source OHT", zone_id=z1.id,
            latitude=8.722, longitude=77.741, capacity_liters=100000.0,
            current_level_pct=70.0, current_volume_liters=70000.0,
            sensor_status="online",
        )
        j1 = Junction(junction_code="J-R1", name="J1", zone_id=z1.id, latitude=8.722, longitude=77.742)
        j2 = Junction(junction_code="J-R2", name="J2", zone_id=z2.id, latitude=8.720, longitude=77.745)
        s.add_all([tank, j1, j2])
        s.flush()

        v_motor = Valve(
            valve_code="V-M1", name="Motorised Link Valve", zone_id=z2.id, junction_id=j1.id,
            latitude=8.721, longitude=77.743, valve_type="motorised",
            supports_position_control=True, confirmed_state="closed", confirmed_position_pct=0.0,
            upstream_pressure_bar=2.5, downstream_pressure_bar=1.8,
            connectivity_status="online",
        )
        v_manual = Valve(
            valve_code="V-MAN", name="Manual Isolation Valve", zone_id=z1.id,
            latitude=8.721, longitude=77.744, valve_type="manual",
            supports_position_control=False, confirmed_state="open", connectivity_status="online",
        )
        s.add_all([v_motor, v_manual])
        s.flush()

        s.add(
            Device(
                device_uid="DEV-VM1", name="Valve Actuator", category="motorised_valve",
                protocol="plc_gateway", assigned_asset_type="valve", assigned_asset_id=v_motor.id,
                health_status="online",
            )
        )

        p1 = Pipeline(
            segment_code="PIPE-R1", name="Main Link", zone_id=z2.id,
            start_junction_id=j1.id, end_junction_id=j2.id, upstream_valve_id=v_motor.id,
            pipeline_role="main", length_meters=250.0, diameter_mm=200.0,
            max_flow_lpm=500.0, operational_status="normal",
        )
        s.add(p1)
        s.flush()
        s.add(
            Sensor(
                sensor_code="SENS-R1", name="Link Flow Sensor", sensor_type="flow", unit="L/min",
                zone_id=z2.id, pipeline_id=p1.id, latitude=8.721, longitude=77.743,
                latest_value=180.0, health_status="online",
            )
        )
        s.commit()
        tank_id, z2_id, vm_id, vman_id, p1_id = tank.id, z2.id, v_motor.id, v_manual.id, p1.id

    # Manual valve cannot be operated remotely
    man_res = client.post(
        f"/api/v1/commands/valves/{vman_id}/operate",
        headers=admin_headers,
        json={"action": "close", "confirm": True},
    )
    assert man_res.status_code == 409

    # Valve preview & duplicate idempotency protection
    prev = client.post(
        f"/api/v1/commands/valves/{vm_id}/operate",
        headers=admin_headers,
        json={"action": "set_position", "position_pct": 50, "confirm": False},
    )
    assert prev.status_code == 200
    assert prev.json()["preview"] is True

    exec_cmd = client.post(
        f"/api/v1/commands/valves/{vm_id}/operate",
        headers=admin_headers,
        json={"action": "set_position", "position_pct": 50, "confirm": True, "idempotency_key": "idem-1"},
    )
    assert exec_cmd.status_code == 200
    assert exec_cmd.json()["command"]["state"] == "confirmed"

    dup_cmd = client.post(
        f"/api/v1/commands/valves/{vm_id}/operate",
        headers=admin_headers,
        json={"action": "open", "confirm": True, "idempotency_key": "idem-1"},
    )
    assert dup_cmd.status_code == 409

    # Rerouting Workflow 2: Analyze -> Save -> Execute -> Verify network state
    anl = client.post(
        "/api/v1/rerouting/analyze",
        headers=admin_headers,
        json={"source_tank_id": tank_id, "destination_zone_id": z2_id, "target_flow_lpm": 200},
    )
    assert anl.status_code == 200
    assert anl.json()["feasible"] is True

    rt = client.post(
        "/api/v1/rerouting/routes",
        headers=admin_headers,
        json={
            "route_code": "RT-TEST-1",
            "name": "Test Reroute to Z2",
            "source_tank_id": tank_id,
            "destination_zone_id": z2_id,
            "pipeline_ids": [p1_id],
            "valve_sequence": anl.json()["recommended_valve_sequence"],
            "target_flow_max_lpm": 200,
        },
    )
    assert rt.status_code == 201
    rt_id = rt.json()["id"]

    exe = client.post(f"/api/v1/rerouting/routes/{rt_id}/execute?confirm=true", headers=admin_headers)
    assert exe.status_code == 200
    assert len(exe.json()["executed_commands"]) >= 1

    # Verify timeout sweep marks expired pending/sent command as timed_out
    with SessionLocal() as s:
        s.add(
            Command(
                command_uid="CMD-TIMEOUT-TEST",
                target_type="valve",
                target_id=vm_id,
                action="open",
                state="sent",
                timeout_at=utc_now() - timedelta(seconds=30),
            )
        )
        s.commit()
        swept = sweep_timed_out_commands(s)
        assert swept == 1
