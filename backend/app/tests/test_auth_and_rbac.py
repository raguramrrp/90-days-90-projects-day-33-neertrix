from fastapi.testclient import TestClient

from app.database.seed import seed_shanthi_nagar_network
from app.models.geography import Locality
from app.tests.conftest import login_token


def test_preloaded_shanthi_nagar_network_and_analytics(client: TestClient, admin_headers: dict[str, str], test_db):
    _db, SessionLocal = test_db
    with SessionLocal() as s:
        loc = s.query(Locality).first()
        seed_shanthi_nagar_network(s, loc)
        s.commit()

    ov = client.get("/api/v1/overview", headers=admin_headers)
    assert ov.status_code == 200
    body = ov.json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["system_connection_status"] == "connected"
    assert body["locality"]["display_label"] == "Shanthi Nagar - Palayamkottai"
    assert body["metrics"]["registered_tanks"] == 2
    assert body["metrics"]["active_zones"] == 5
    assert body["metrics"]["connected_sensors"] == 10
    assert len(body["map_data"]["pipelines"]) >= 10
    assert len(body["map_data"]["valves"]) == 6

    an = client.get("/api/v1/analytics/summary?days=7", headers=admin_headers)
    assert an.status_code == 200
    an_body = an.json()
    assert len(an_body["street_consumption"]) == 10
    assert an_body["operational_kpis"]["avg_water_per_street_liters"] > 0
    assert an_body["operational_kpis"]["avg_water_speed_mps"] > 0
    assert an_body["operational_kpis"]["avg_network_pressure_bar"] > 0

    an14 = client.get("/api/v1/analytics/summary?days=14", headers=admin_headers).json()
    an30 = client.get("/api/v1/analytics/summary?days=30", headers=admin_headers).json()
    assert an14["operational_kpis"]["total_consumed_liters"] > an_body["operational_kpis"]["total_consumed_liters"]
    assert an30["operational_kpis"]["total_consumed_liters"] > an14["operational_kpis"]["total_consumed_liters"]
    assert len(an14["charts"]["household_consumption_daily"]["x"]) > len(an_body["charts"]["household_consumption_daily"]["x"])


def test_rbac_permissions_and_household_privacy(client: TestClient, admin_headers: dict[str, str]):
    # Create a read-only analyst and a complaint officer
    r1 = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "analyst1",
            "email": "analyst1@neertrix.local",
            "full_name": "Test Analyst",
            "password": "Password@123",
            "role_slugs": ["read_only_analyst"],
        },
    )
    assert r1.status_code == 201

    analyst_tok = login_token(client, "analyst1", "Password@123")
    analyst_headers = {"Authorization": f"Bearer {analyst_tok}"}

    # Analyst cannot create users or modify system settings or operate valves
    assert client.get("/api/v1/users", headers=analyst_headers).status_code == 403
    assert client.put("/api/v1/settings/command_policy", headers=analyst_headers, json={"timeout_seconds": 30}).status_code == 403
    assert (
        client.post(
            "/api/v1/commands/valves/1/operate",
            headers=analyst_headers,
            json={"action": "open", "confirm": False},
        ).status_code
        == 403
    )

    # Household listing hides individual PII from analyst
    hh = client.get("/api/v1/households", headers=analyst_headers)
    assert hh.status_code == 200
    assert hh.json()["privacy_mode"] == "aggregated_only"
    assert hh.json()["items"] == []

    # Audit log contains login and user creation events
    aud = client.get("/api/v1/audit-logs", headers=admin_headers)
    assert aud.status_code == 200
    assert len(aud.json()) >= 2
