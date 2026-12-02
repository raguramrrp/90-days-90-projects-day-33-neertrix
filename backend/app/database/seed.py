from datetime import time as dt_time
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings, utc_now
from app.core.logging import get_logger
from app.models.audit import SystemSetting
from app.models.auth import Permission, Role, User
from app.models.complaints import Complaint
from app.models.geography import Locality, Street, Zone
from app.models.household import Household, HouseholdMeter
from app.models.infrastructure import Device, Junction, Pipeline, Pump, Sensor, Tank, Valve
from app.models.intelligence import Alert, Anomaly
from app.models.operations import DistributionSchedule, RouteConfiguration
from app.models.telemetry import HouseholdReading, Measurement, TankReading
from app.security.auth import hash_password

logger = get_logger("seed")

PERMISSION_DEFINITIONS = [
    ("assets.read", "View tanks, pumps, pipelines, valves, sensors, and map topology", "assets"),
    ("assets.manage", "Create, edit, import, and disable infrastructure and geography assets", "assets"),
    ("tank.automate", "Configure tank thresholds and automatic filling rules", "tanks"),
    ("pump.operate", "Start, stop, and emergency-stop pumps/motors", "pumps"),
    ("valve.operate", "Open, close, and position motorised valves", "valves"),
    ("rerouting.execute", "Analyze, preview, execute, and restore water rerouting", "rerouting"),
    ("schedule.read", "View area distribution schedules", "schedules"),
    ("schedule.manage", "Create, edit, override, and delete distribution schedules", "schedules"),
    ("pressure.manage", "Configure pressure target ranges and pressure control settings", "pressure"),
    ("household.aggregate.read", "View aggregated zone/street water usage", "households"),
    ("household.detail.read", "View individual household meter readings and protected identifiers", "households"),
    ("household.manage", "Register and update household meters and ingest readings", "households"),
    ("complaints.read", "View water complaints and dashboard summaries", "complaints"),
    ("complaints.manage", "Assign, investigate, resolve, or reject complaints", "complaints"),
    ("anomalies.read", "View detected anomalies and investigation evidence", "intelligence"),
    ("anomalies.manage", "Run anomaly scans and update anomaly investigation status", "intelligence"),
    ("alerts.read", "View operational alerts and notifications", "alerts"),
    ("alerts.manage", "Acknowledge, assign, and resolve operational alerts", "alerts"),
    ("devices.read", "View registered IoT devices and connectivity health", "devices"),
    ("devices.manage", "Register, configure, and ingest data for IoT/Modbus/MQTT devices", "devices"),
    ("analytics.read", "View water balance, analytics, and export CSV/PDF reports", "analytics"),
    ("users.manage", "Manage users, roles, and access permissions", "users"),
    ("audit.read", "View immutable operational audit logs", "audit"),
    ("settings.manage", "Manage system operational policies", "settings"),
    ("maintenance.manage", "Create maintenance records and safety lockouts", "maintenance"),
]

ROLE_MATRIX = {
    "system_administrator": {
        "name": "System Administrator",
        "description": "Full platform administration, security, device integration, and operational governance.",
        "permissions": [code for code, _, _ in PERMISSION_DEFINITIONS],
    },
    "water_operations_manager": {
        "name": "Water Operations Manager",
        "description": "Manages network configuration, automation rules, rerouting, schedules, pressure, and investigations.",
        "permissions": [
            "assets.read", "assets.manage", "tank.automate", "pump.operate", "valve.operate",
            "rerouting.execute", "schedule.read", "schedule.manage", "pressure.manage",
            "household.aggregate.read", "household.detail.read", "household.manage",
            "complaints.read", "complaints.manage", "anomalies.read", "anomalies.manage",
            "alerts.read", "alerts.manage", "devices.read", "analytics.read",
            "audit.read", "maintenance.manage",
        ],
    },
    "control_room_operator": {
        "name": "Control Room Operator",
        "description": "Executes authorised valve, pump, rerouting, and schedule override operations.",
        "permissions": [
            "assets.read", "pump.operate", "valve.operate", "rerouting.execute",
            "schedule.read", "schedule.manage", "pressure.manage",
            "household.aggregate.read", "complaints.read", "complaints.manage",
            "anomalies.read", "anomalies.manage", "alerts.read", "alerts.manage",
            "devices.read", "analytics.read", "audit.read",
        ],
    },
    "maintenance_technician": {
        "name": "Maintenance Technician",
        "description": "Maintains field sensors, controllers, lockouts, and investigates physical faults.",
        "permissions": [
            "assets.read", "schedule.read", "household.aggregate.read",
            "complaints.read", "complaints.manage", "anomalies.read", "anomalies.manage",
            "alerts.read", "alerts.manage", "devices.read", "devices.manage",
            "analytics.read", "maintenance.manage",
        ],
    },
    "complaint_officer": {
        "name": "Complaint Officer",
        "description": "Handles water complaint triage, operator assignment, and resolution tracking.",
        "permissions": [
            "assets.read", "schedule.read", "household.aggregate.read",
            "complaints.read", "complaints.manage", "alerts.read", "analytics.read",
        ],
    },
    "read_only_analyst": {
        "name": "Read-only Analyst",
        "description": "Inspects aggregated water balance, analytics, anomalies, and schedules without control access.",
        "permissions": [
            "assets.read", "schedule.read", "household.aggregate.read",
            "complaints.read", "anomalies.read", "alerts.read", "analytics.read",
        ],
    },
}


def seed_shanthi_nagar_network(db: Session, locality: Locality) -> None:
    """
    Preload the Shanthi Nagar, Palayamkottai distribution topology with connected
    pump stations, overhead tanks, main trunk to street branch pipelines, valves,
    active sensors, household meters, schedules, and complaints.
    """
    if db.scalar(select(Zone.id).limit(1)) is not None:
        return

    now = utc_now()

    # 5 Distribution Zones across Shanthi Nagar & Palayamkottai
    z_north = Zone(
        locality_id=locality.id, code="SN-NORTH", name="Shanthi Nagar North",
        ward_number="W-18", target_pressure_min_bar=1.8, target_pressure_max_bar=3.5,
        center_lat=8.7232, center_lng=77.7436,
        boundary_geojson={"type": "Polygon", "coordinates": [[[77.7408, 8.7222], [77.7464, 8.7222], [77.7464, 8.7244], [77.7408, 8.7244], [77.7408, 8.7222]]]},
        verification_status="verified", operational_status="active",
    )
    z_main = Zone(
        locality_id=locality.id, code="SN-MAIN", name="Main Road",
        ward_number="W-19", target_pressure_min_bar=1.8, target_pressure_max_bar=3.5,
        center_lat=8.7204, center_lng=77.7420,
        boundary_geojson={"type": "Polygon", "coordinates": [[[77.7396, 8.7194], [77.7444, 8.7194], [77.7444, 8.7216], [77.7396, 8.7216], [77.7396, 8.7194]]]},
        verification_status="verified", operational_status="active",
    )
    z_south = Zone(
        locality_id=locality.id, code="SN-SOUTH", name="Shanthi Nagar South",
        ward_number="W-20", target_pressure_min_bar=1.8, target_pressure_max_bar=3.4,
        center_lat=8.7176, center_lng=77.7418,
        boundary_geojson={"type": "Polygon", "coordinates": [[[77.7392, 8.7165], [77.7442, 8.7165], [77.7442, 8.7188], [77.7392, 8.7188], [77.7392, 8.7165]]]},
        verification_status="verified", operational_status="active",
    )
    z_ext = Zone(
        locality_id=locality.id, code="SN-EXT", name="Extension",
        ward_number="W-21", target_pressure_min_bar=1.7, target_pressure_max_bar=3.4,
        center_lat=8.7208, center_lng=77.7478,
        boundary_geojson={"type": "Polygon", "coordinates": [[[77.7452, 8.7195], [77.7504, 8.7195], [77.7504, 8.7224], [77.7452, 8.7224], [77.7452, 8.7195]]]},
        verification_status="verified", operational_status="active",
    )
    z_res = Zone(
        locality_id=locality.id, code="SN-RES", name="Residential Block",
        ward_number="W-22", target_pressure_min_bar=1.7, target_pressure_max_bar=3.3,
        center_lat=8.7178, center_lng=77.7476,
        boundary_geojson={"type": "Polygon", "coordinates": [[[77.7452, 8.7166], [77.7502, 8.7166], [77.7502, 8.7190], [77.7452, 8.7190], [77.7452, 8.7166]]]},
        verification_status="verified", operational_status="active",
    )
    db.add_all([z_north, z_main, z_south, z_ext, z_res])
    db.flush()

    # Streets per Zone
    streets = [
        Street(zone_id=z_north.id, name="1st Cross Street", street_code="ST-N1", household_count_estimate=42),
        Street(zone_id=z_north.id, name="2nd Cross Street", street_code="ST-N2", household_count_estimate=38),
        Street(zone_id=z_main.id, name="Palay Market Main Road", street_code="ST-M1", household_count_estimate=55),
        Street(zone_id=z_main.id, name="South Bazaar Street", street_code="ST-M2", household_count_estimate=44),
        Street(zone_id=z_south.id, name="High Ground Feeder Lane", street_code="ST-S1", household_count_estimate=36),
        Street(zone_id=z_south.id, name="4th Cross South Street", street_code="ST-S2", household_count_estimate=30),
        Street(zone_id=z_ext.id, name="17th Street Extension", street_code="ST-E1", household_count_estimate=48),
        Street(zone_id=z_ext.id, name="19th Street Extension", street_code="ST-E2", household_count_estimate=40),
        Street(zone_id=z_res.id, name="21st Street Residential", street_code="ST-R1", household_count_estimate=52),
        Street(zone_id=z_res.id, name="60 Feet Avenue", street_code="ST-R2", household_count_estimate=46),
    ]
    db.add_all(streets)
    db.flush()

    # 2 Overhead Tanks
    t_main = Tank(
        tank_code="OHT-SN-01", name="Shanthi Nagar Main OHT", zone_id=z_north.id,
        latitude=8.7224, longitude=77.7412, capacity_liters=250000.0,
        current_level_pct=72.0, current_volume_liters=180000.0,
        auto_fill_start_pct=30.0, auto_fill_stop_pct=88.0, auto_control_enabled=True,
        inlet_flow_lpm=480.0, outlet_flow_lpm=415.0, sensor_status="online",
        last_telemetry_at=now, verification_status="verified",
    )
    t_ext = Tank(
        tank_code="OHT-SN-02", name="Extension Booster OHT", zone_id=z_ext.id,
        latitude=8.7216, longitude=77.7478, capacity_liters=150000.0,
        current_level_pct=64.0, current_volume_liters=96000.0,
        auto_fill_start_pct=30.0, auto_fill_stop_pct=86.0, auto_control_enabled=True,
        inlet_flow_lpm=310.0, outlet_flow_lpm=265.0, sensor_status="online",
        last_telemetry_at=now, verification_status="verified",
    )
    db.add_all([t_main, t_ext])
    db.flush()

    # 3 Active Pump Stations placed directly at source & tank manifolds
    p_intake = Pump(
        pump_code="PMP-01", name="Palayamkottai Intake Pump Station", tank_id=t_main.id, zone_id=z_main.id,
        latitude=8.7204, longitude=77.7382, rated_power_kw=22.0, max_flow_lpm=550.0, vfd_supported=True,
        confirmed_state="running", connectivity_status="online",
        last_started_at=now - timedelta(minutes=45), last_confirmed_at=now,
    )
    p_oht = Pump(
        pump_code="PMP-02", name="OHT-01 Sump Transfer Motor", tank_id=t_main.id, zone_id=z_north.id,
        latitude=8.7222, longitude=77.7406, rated_power_kw=15.0, max_flow_lpm=420.0, vfd_supported=False,
        confirmed_state="running", connectivity_status="online",
        last_started_at=now - timedelta(minutes=30), last_confirmed_at=now,
    )
    p_ext = Pump(
        pump_code="PMP-03", name="Extension Booster Motor", tank_id=t_ext.id, zone_id=z_ext.id,
        latitude=8.7214, longitude=77.7472, rated_power_kw=12.5, max_flow_lpm=340.0, vfd_supported=True,
        confirmed_state="running", connectivity_status="online",
        last_started_at=now - timedelta(minutes=20), last_confirmed_at=now,
    )
    db.add_all([p_intake, p_oht, p_ext])
    db.flush()

    # Connected Network Junctions (exact coordinates connecting pump -> OHT -> main trunk -> street manifolds)
    j_src = Junction(junction_code="J-SRC", name="Intake Pump Header", zone_id=z_main.id, latitude=8.7204, longitude=77.7382)
    j_oht = Junction(junction_code="J-OHT1", name="Main OHT Manifold", zone_id=z_north.id, latitude=8.7224, longitude=77.7412)
    j_n_hub = Junction(junction_code="J-N-HUB", name="North Trunk Split", zone_id=z_north.id, latitude=8.7224, longitude=77.7438)
    j_n_st = Junction(junction_code="J-N-ST", name="1st & 2nd Cross Feed", zone_id=z_north.id, latitude=8.7236, longitude=77.7450)
    j_c_hub = Junction(junction_code="J-C-HUB", name="Central Distribution Hub", zone_id=z_main.id, latitude=8.7204, longitude=77.7438)
    j_m_st = Junction(junction_code="J-M-ST", name="Palay Market Street Feed", zone_id=z_main.id, latitude=8.7204, longitude=77.7410)
    j_e_hub = Junction(junction_code="J-E-HUB", name="Extension Manifold", zone_id=z_ext.id, latitude=8.7206, longitude=77.7476)
    j_e_st = Junction(junction_code="J-E-ST", name="17th & 19th Street Feed", zone_id=z_ext.id, latitude=8.7216, longitude=77.7492)
    j_s_hub = Junction(junction_code="J-S-HUB", name="South Main Junction", zone_id=z_south.id, latitude=8.7182, longitude=77.7434)
    j_s_st = Junction(junction_code="J-S-ST", name="High Ground Street Tail", zone_id=z_south.id, latitude=8.7172, longitude=77.7406)
    j_r_hub = Junction(junction_code="J-R-HUB", name="Residential Block Split", zone_id=z_res.id, latitude=8.7182, longitude=77.7476)
    j_r_st = Junction(junction_code="J-R-ST", name="21st Street & 60ft Ave", zone_id=z_res.id, latitude=8.7172, longitude=77.7492)
    db.add_all([j_src, j_oht, j_n_hub, j_n_st, j_c_hub, j_m_st, j_e_hub, j_e_st, j_s_hub, j_s_st, j_r_hub, j_r_st])
    db.flush()

    # 6 Motorised & PRV Valves mounted on exact junction/pipeline coordinates
    v1 = Valve(
        valve_code="V-01", name="North Trunk Control Valve", zone_id=z_north.id, junction_id=j_n_hub.id,
        latitude=8.7228, longitude=77.7442, valve_type="motorised", supports_position_control=True,
        confirmed_state="open", confirmed_position_pct=100.0, upstream_pressure_bar=2.9, downstream_pressure_bar=2.8,
        connectivity_status="online", controller_feedback="Limit switch OPEN confirmed", last_operation_at=now - timedelta(hours=2),
    )
    v2 = Valve(
        valve_code="V-02", name="Main Road Feeder Valve", zone_id=z_main.id, junction_id=j_c_hub.id,
        latitude=8.7204, longitude=77.7426, valve_type="motorised", supports_position_control=True,
        confirmed_state="open", confirmed_position_pct=100.0, upstream_pressure_bar=2.8, downstream_pressure_bar=2.7,
        connectivity_status="online", controller_feedback="Limit switch OPEN confirmed", last_operation_at=now - timedelta(hours=3),
    )
    v3 = Valve(
        valve_code="V-03", name="Extension Pressure Regulating Valve", zone_id=z_ext.id, junction_id=j_e_hub.id,
        latitude=8.7205, longitude=77.7460, valve_type="prv", supports_position_control=True,
        confirmed_state="open", confirmed_position_pct=85.0, upstream_pressure_bar=2.8, downstream_pressure_bar=2.4,
        connectivity_status="online", controller_feedback="Modulated at 85% opening", last_operation_at=now - timedelta(hours=1),
    )
    v4 = Valve(
        valve_code="V-04", name="Shanthi Nagar South Valve", zone_id=z_south.id, junction_id=j_s_hub.id,
        latitude=8.7182, longitude=77.7424, valve_type="motorised", supports_position_control=True,
        confirmed_state="closed", confirmed_position_pct=0.0, upstream_pressure_bar=2.4, downstream_pressure_bar=1.25,
        connectivity_status="online", controller_feedback="Closed per alternate schedule window", last_operation_at=now - timedelta(minutes=50),
    )
    v5 = Valve(
        valve_code="V-05", name="Residential Block Valve", zone_id=z_res.id, junction_id=j_r_hub.id,
        latitude=8.7192, longitude=77.7476, valve_type="motorised", supports_position_control=True,
        confirmed_state="open", confirmed_position_pct=100.0, upstream_pressure_bar=2.5, downstream_pressure_bar=2.4,
        connectivity_status="online", controller_feedback="Limit switch OPEN confirmed", last_operation_at=now - timedelta(hours=2),
    )
    v6 = Valve(
        valve_code="V-06", name="South-Residential Tie Bypass", zone_id=z_south.id, junction_id=j_s_hub.id,
        latitude=8.7180, longitude=77.7454, valve_type="motorised", supports_position_control=True,
        confirmed_state="closed", confirmed_position_pct=0.0, upstream_pressure_bar=2.4, downstream_pressure_bar=1.9,
        connectivity_status="online", controller_feedback="Standby isolation closed", last_operation_at=now - timedelta(hours=5),
    )
    db.add_all([v1, v2, v3, v4, v5, v6])
    db.flush()

    # Connected Pipelines: Intake -> OHT -> Main Trunk -> Central Hub -> Street Branch Links
    pipes = [
        Pipeline(
            segment_code="PIPE-TRK-01", name="Intake Rising Main (Pump -> OHT)", zone_id=z_main.id,
            start_junction_id=j_src.id, end_junction_id=j_oht.id, pipeline_role="main",
            length_meters=410.0, diameter_mm=300.0, material="DI", expected_pressure_bar=3.0,
            min_pressure_bar=1.8, max_pressure_bar=4.8, max_flow_lpm=650.0,
            coordinates_geojson=[[77.7382, 8.7204], [77.7396, 8.7216], [77.7412, 8.7224]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-TRK-02", name="OHT North Trunk Feeder", zone_id=z_north.id,
            start_junction_id=j_oht.id, end_junction_id=j_n_hub.id, upstream_valve_id=v1.id,
            pipeline_role="main", length_meters=290.0, diameter_mm=250.0, material="DI",
            expected_pressure_bar=2.8, min_pressure_bar=1.6, max_pressure_bar=4.5, max_flow_lpm=580.0,
            coordinates_geojson=[[77.7412, 8.7224], [77.7438, 8.7224]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-STR-N1", name="1st & 2nd Cross Street Branch", zone_id=z_north.id,
            start_junction_id=j_n_hub.id, end_junction_id=j_n_st.id, upstream_valve_id=v1.id,
            pipeline_role="branch", length_meters=195.0, diameter_mm=150.0, material="HDPE",
            expected_pressure_bar=2.7, min_pressure_bar=1.5, max_pressure_bar=4.0, max_flow_lpm=320.0,
            coordinates_geojson=[[77.7438, 8.7224], [77.7442, 8.7228], [77.7450, 8.7236]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-TRK-03", name="Central Spine Trunk (North -> Main)", zone_id=z_main.id,
            start_junction_id=j_n_hub.id, end_junction_id=j_c_hub.id, upstream_valve_id=v2.id,
            pipeline_role="main", length_meters=240.0, diameter_mm=250.0, material="DI",
            expected_pressure_bar=2.75, min_pressure_bar=1.6, max_pressure_bar=4.5, max_flow_lpm=560.0,
            coordinates_geojson=[[77.7438, 8.7224], [77.7438, 8.7204]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-STR-M1", name="Palay Market & Bazaar Street Branch", zone_id=z_main.id,
            start_junction_id=j_c_hub.id, end_junction_id=j_m_st.id, upstream_valve_id=v2.id,
            pipeline_role="branch", length_meters=310.0, diameter_mm=150.0, material="HDPE",
            expected_pressure_bar=2.6, min_pressure_bar=1.5, max_pressure_bar=4.0, max_flow_lpm=340.0,
            coordinates_geojson=[[77.7438, 8.7204], [77.7426, 8.7204], [77.7410, 8.7204]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-TRK-04", name="Extension Feeder Link (Main -> Ext)", zone_id=z_ext.id,
            start_junction_id=j_c_hub.id, end_junction_id=j_e_hub.id, upstream_valve_id=v3.id,
            pipeline_role="main", length_meters=420.0, diameter_mm=200.0, material="DI",
            expected_pressure_bar=2.5, min_pressure_bar=1.5, max_pressure_bar=4.2, max_flow_lpm=420.0,
            coordinates_geojson=[[77.7438, 8.7204], [77.7460, 8.7205], [77.7476, 8.7206]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-STR-E1", name="17th & 19th Street Extension Branch", zone_id=z_ext.id,
            start_junction_id=j_e_hub.id, end_junction_id=j_e_st.id, upstream_valve_id=v3.id,
            pipeline_role="branch", length_meters=210.0, diameter_mm=150.0, material="HDPE",
            expected_pressure_bar=2.4, min_pressure_bar=1.4, max_pressure_bar=4.0, max_flow_lpm=300.0,
            coordinates_geojson=[[77.7476, 8.7206], [77.7478, 8.7216], [77.7492, 8.7216]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-STR-R1", name="Residential Block & 21st Street Branch", zone_id=z_res.id,
            start_junction_id=j_e_hub.id, end_junction_id=j_r_st.id, upstream_valve_id=v5.id,
            pipeline_role="branch", length_meters=390.0, diameter_mm=150.0, material="HDPE",
            expected_pressure_bar=2.4, min_pressure_bar=1.4, max_pressure_bar=4.0, max_flow_lpm=310.0,
            coordinates_geojson=[[77.7476, 8.7206], [77.7476, 8.7192], [77.7476, 8.7182], [77.7492, 8.7172]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-TRK-05", name="South Spine Link (Main -> South)", zone_id=z_south.id,
            start_junction_id=j_c_hub.id, end_junction_id=j_s_hub.id, upstream_valve_id=v4.id,
            pipeline_role="main", length_meters=260.0, diameter_mm=200.0, material="DI",
            expected_pressure_bar=2.4, min_pressure_bar=1.5, max_pressure_bar=4.0, max_flow_lpm=380.0,
            coordinates_geojson=[[77.7438, 8.7204], [77.7434, 8.7182]],
            operational_status="normal",
        ),
        Pipeline(
            segment_code="PIPE-STR-S1", name="High Ground & 4th Cross South Branch", zone_id=z_south.id,
            start_junction_id=j_s_hub.id, end_junction_id=j_s_st.id, upstream_valve_id=v4.id,
            pipeline_role="branch", length_meters=330.0, diameter_mm=150.0, material="HDPE",
            expected_pressure_bar=2.3, min_pressure_bar=1.5, max_pressure_bar=4.0, max_flow_lpm=290.0,
            coordinates_geojson=[[77.7434, 8.7182], [77.7424, 8.7182], [77.7406, 8.7172]],
            operational_status="attention",
        ),
        Pipeline(
            segment_code="PIPE-TIE-01", name="South-Residential Tie-Line", zone_id=z_south.id,
            start_junction_id=j_s_hub.id, end_junction_id=j_r_hub.id, upstream_valve_id=v6.id,
            pipeline_role="branch", length_meters=450.0, diameter_mm=150.0, material="DI",
            expected_pressure_bar=2.3, min_pressure_bar=1.4, max_pressure_bar=4.0, max_flow_lpm=300.0,
            coordinates_geojson=[[77.7434, 8.7182], [77.7454, 8.7180], [77.7476, 8.7182]],
            operational_status="normal",
        ),
    ]
    db.add_all(pipes)
    db.flush()

    # 10 Online Sensors (Pressure + Flow across main & street segments)
    sensors = [
        Sensor(sensor_code="PS-01", name="Rising Main Pressure", sensor_type="pressure", unit="bar", zone_id=z_main.id, pipeline_id=pipes[0].id, latitude=8.7212, longitude=77.7394, latest_value=2.95, health_status="online", last_reading_at=now),
        Sensor(sensor_code="FS-01", name="Rising Main Flow", sensor_type="flow", unit="L/min", zone_id=z_main.id, pipeline_id=pipes[0].id, latitude=8.7218, longitude=77.7402, latest_value=480.0, health_status="online", last_reading_at=now),
        Sensor(sensor_code="PS-02", name="North Trunk Pressure", sensor_type="pressure", unit="bar", zone_id=z_north.id, pipeline_id=pipes[1].id, latitude=8.7224, longitude=77.7425, latest_value=2.82, health_status="online", last_reading_at=now),
        Sensor(sensor_code="FS-02", name="North Street Flow", sensor_type="flow", unit="L/min", zone_id=z_north.id, pipeline_id=pipes[2].id, latitude=8.7232, longitude=77.7446, latest_value=145.0, health_status="online", last_reading_at=now),
        Sensor(sensor_code="PS-03", name="Main Bazaar Pressure", sensor_type="pressure", unit="bar", zone_id=z_main.id, pipeline_id=pipes[4].id, latitude=8.7204, longitude=77.7418, latest_value=2.65, health_status="online", last_reading_at=now),
        Sensor(sensor_code="FS-03", name="Main Bazaar Flow", sensor_type="flow", unit="L/min", zone_id=z_main.id, pipeline_id=pipes[4].id, latitude=8.7204, longitude=77.7412, latest_value=165.0, health_status="online", last_reading_at=now),
        Sensor(sensor_code="PS-04", name="Extension Pressure", sensor_type="pressure", unit="bar", zone_id=z_ext.id, pipeline_id=pipes[6].id, latitude=8.7212, longitude=77.7484, latest_value=2.42, health_status="online", last_reading_at=now),
        Sensor(sensor_code="FS-04", name="Extension Flow", sensor_type="flow", unit="L/min", zone_id=z_ext.id, pipeline_id=pipes[6].id, latitude=8.7216, longitude=77.7488, latest_value=132.0, health_status="online", last_reading_at=now),
        Sensor(sensor_code="PS-05", name="South Tail Pressure", sensor_type="pressure", unit="bar", zone_id=z_south.id, pipeline_id=pipes[9].id, latitude=8.7176, longitude=77.7414, latest_value=1.25, health_status="online", last_reading_at=now),
        Sensor(sensor_code="FS-05", name="Residential Block Flow", sensor_type="flow", unit="L/min", zone_id=z_res.id, pipeline_id=pipes[7].id, latitude=8.7182, longitude=77.7482, latest_value=118.0, health_status="online", last_reading_at=now),
    ]
    db.add_all(sensors)
    db.flush()

    # 30-day historical sensor & tank telemetry (daily/6-hourly across 30 days + hourly for latest 24h)
    for d in range(29, 0, -1):
        for hr_slot in (6, 12, 18, 23):
            ts = now - timedelta(days=d) + timedelta(hours=hr_slot - now.hour)
            seasonal = 0.88 + ((30 - d) % 7) * 0.03 + (0.04 if hr_slot in (6, 18) else -0.02)
            db.add(TankReading(tank_id=t_main.id, level_pct=round(62.0 + (hr_slot % 11), 1), volume_liters=round(155000.0 + hr_slot * 1200, 1), inlet_flow_lpm=round(455.0 * seasonal, 1), outlet_flow_lpm=round(395.0 * seasonal, 1), recorded_at=ts))
            db.add(TankReading(tank_id=t_ext.id, level_pct=round(56.0 + (hr_slot % 9), 1), volume_liters=round(84000.0 + hr_slot * 700, 1), inlet_flow_lpm=round(295.0 * seasonal, 1), outlet_flow_lpm=round(250.0 * seasonal, 1), recorded_at=ts))
            for sens in sensors:
                base = sens.latest_value or 2.5
                if sens.sensor_code == "PS-05":
                    val = round(2.25 * seasonal, 2)
                else:
                    val = round(base * seasonal, 2)
                db.add(Measurement(sensor_id=sens.id, zone_id=sens.zone_id, pipeline_id=sens.pipeline_id, metric_type=sens.sensor_type, value=val, unit=sens.unit, recorded_at=ts))

    for h in range(12):
        ts = now - timedelta(hours=11 - h)
        db.add(TankReading(tank_id=t_main.id, level_pct=66.0 + (h % 7), volume_liters=165000.0 + h * 1200, inlet_flow_lpm=475.0, outlet_flow_lpm=410.0, recorded_at=ts))
        db.add(TankReading(tank_id=t_ext.id, level_pct=59.0 + (h % 6), volume_liters=88500.0 + h * 650, inlet_flow_lpm=305.0, outlet_flow_lpm=260.0, recorded_at=ts))
        for sens in sensors:
            base = sens.latest_value or 2.5
            val = base if h == 11 else (2.35 if sens.sensor_code == "PS-05" and h < 10 else round(base * (0.96 + (h % 5) * 0.02), 2))
            db.add(Measurement(sensor_id=sens.id, zone_id=sens.zone_id, pipeline_id=sens.pipeline_id, metric_type=sens.sensor_type, value=val, unit=sens.unit, recorded_at=ts))

    # Registered PLC Controllers & Gateways (all online, protocol=plc_gateway)
    for uid, name, cat, atype, aid, z_id in [
        ("PLC-PMP-01", "Intake Pump VFD Controller", "pump_controller", "pump", p_intake.id, z_main.id),
        ("PLC-PMP-02", "OHT Transfer Motor Starter", "pump_controller", "pump", p_oht.id, z_north.id),
        ("PLC-PMP-03", "Extension Booster VFD", "pump_controller", "pump", p_ext.id, z_ext.id),
        ("ACT-V-01", "North Trunk Valve Actuator", "motorised_valve", "valve", v1.id, z_north.id),
        ("ACT-V-02", "Main Road Valve Actuator", "motorised_valve", "valve", v2.id, z_main.id),
        ("ACT-V-03", "Extension PRV Controller", "motorised_valve", "valve", v3.id, z_ext.id),
        ("ACT-V-04", "South Feeder Valve Actuator", "motorised_valve", "valve", v4.id, z_south.id),
        ("ACT-V-05", "Residential Valve Actuator", "motorised_valve", "valve", v5.id, z_res.id),
        ("ACT-V-06", "South-Residential Tie Actuator", "motorised_valve", "valve", v6.id, z_south.id),
        ("GW-SN-CORE", "Shanthi Nagar Field SCADA Gateway", "gateway", "tank", t_main.id, z_north.id),
    ]:
        db.add(Device(device_uid=uid, name=name, category=cat, protocol="plc_gateway", assigned_asset_type=atype, assigned_asset_id=aid, zone_id=z_id, health_status="online", firmware_version="v2.4.1", last_communication_at=now))

    # Rerouting plan
    route_bypass = RouteConfiguration(
        route_code="RT-SOUTH-BYP", name="South Bypass via Residential Tie-Line",
        source_tank_id=t_ext.id, destination_zone_id=z_south.id,
        pipeline_ids=[pipes[7].id, pipes[10].id, pipes[9].id],
        valve_sequence=[
            {"valve_id": v5.id, "valve_code": v5.valve_code, "action": "open", "position_pct": 100.0},
            {"valve_id": v6.id, "valve_code": v6.valve_code, "action": "open", "position_pct": 100.0},
        ],
        route_mode="temporary", status="configured",
    )
    db.add(route_bypass)
    db.flush()

    # Distribution Schedules (IST)
    db.add_all([
        DistributionSchedule(schedule_code="SCH-N-01", name="Shanthi Nagar North Morning", zone_id=z_north.id, source_tank_id=t_main.id, recurrence_type="odd_date", supply_start_time=dt_time(6, 0), supply_end_time=dt_time(8, 0), target_pressure_bar=2.7, max_flow_lpm=360.0),
        DistributionSchedule(schedule_code="SCH-E-01", name="Extension Morning Supply", zone_id=z_ext.id, source_tank_id=t_ext.id, recurrence_type="even_date", supply_start_time=dt_time(6, 0), supply_end_time=dt_time(8, 0), target_pressure_bar=2.5, max_flow_lpm=300.0),
        DistributionSchedule(schedule_code="SCH-M-01", name="Main Road Daily Supply", zone_id=z_main.id, source_tank_id=t_main.id, recurrence_type="daily", supply_start_time=dt_time(6, 30), supply_end_time=dt_time(8, 30), target_pressure_bar=2.6, max_flow_lpm=340.0),
        DistributionSchedule(schedule_code="SCH-S-01", name="Shanthi Nagar South Alternate", zone_id=z_south.id, source_tank_id=t_main.id, route_id=route_bypass.id, recurrence_type="odd_date", supply_start_time=dt_time(8, 30), supply_end_time=dt_time(10, 30), target_pressure_bar=2.4, max_flow_lpm=280.0),
    ])

    # Household Meters & 30-Day Street Consumption History
    street_profiles = [
        (z_north, streets[0], "SN-HH-101", "MTR-SN-101", 620.0),
        (z_north, streets[1], "SN-HH-102", "MTR-SN-102", 540.0),
        (z_main, streets[2], "SN-HH-201", "MTR-SN-201", 780.0),
        (z_main, streets[3], "SN-HH-202", "MTR-SN-202", 690.0),
        (z_south, streets[4], "SN-HH-301", "MTR-SN-301", 490.0),
        (z_south, streets[5], "SN-HH-302", "MTR-SN-302", 450.0),
        (z_ext, streets[6], "SN-HH-401", "MTR-SN-401", 610.0),
        (z_ext, streets[7], "SN-HH-402", "MTR-SN-402", 570.0),
        (z_res, streets[8], "SN-HH-501", "MTR-SN-501", 710.0),
        (z_res, streets[9], "SN-HH-502", "MTR-SN-502", 660.0),
    ]
    for z, st, href, mid, daily_avg in street_profiles:
        hh = Household(household_ref=href, zone_id=z.id, street_id=st.id, street_name=st.name, occupant_label_protected=f"Connection {href}")
        db.add(hh)
        db.flush()
        cum = 25000.0 + daily_avg * 30
        hm = HouseholdMeter(meter_id=mid, household_id=hh.id, current_reading_liters=cum, previous_reading_liters=cum - daily_avg, status="active", last_reading_at=now)
        db.add(hm)
        db.flush()
        running_cum = 25000.0
        for d in range(30):
            # Vary consumption smoothly over 30 days (weekend/weekday & rising recent week)
            factor = 0.85 + ((29 - d) % 6) * 0.04 + (0.08 if d >= 23 else 0.0)
            delta = round(daily_avg * factor, 1)
            running_cum += delta
            db.add(HouseholdReading(meter_id=hm.id, cumulative_liters=round(running_cum, 1), delta_liters=delta, flow_rate_lpm=4.8, recorded_at=now - timedelta(days=29 - d)))

    # Complaints for Operator Triage (View & Manage)
    db.add_all([
        Complaint(
            complaint_number="C-1034", submitted_at=now - timedelta(hours=2),
            zone_id=z_south.id, area_name="Shanthi Nagar South", street_name="High Ground Feeder Lane",
            category="low_water_pressure", description="Tail-end residences reporting pressure drop below 1.3 bar during morning supply.",
            linked_pipeline_id=pipes[9].id, priority="high", status="under_review",
        ),
        Complaint(
            complaint_number="C-1033", submitted_at=now - timedelta(hours=6),
            zone_id=z_main.id, area_name="Main Road", street_name="Palay Market Main Road",
            category="irregular_water_supply", description="Supply started 25 minutes behind schedule near market junction.",
            linked_pipeline_id=pipes[4].id, priority="medium", status="in_progress",
        ),
        Complaint(
            complaint_number="C-1032", submitted_at=now - timedelta(days=1),
            zone_id=z_ext.id, area_name="Extension", street_name="17th Street Extension",
            category="water_leakage", description="Minor seepage observed near valve chamber cover at 17th Street.",
            linked_pipeline_id=pipes[6].id, priority="medium", status="resolved",
            resolution_notes="Gland packing tightened and chamber inspected.", closed_at=now - timedelta(hours=12),
        ),
    ])

    # Active Anomaly & Alert for South Tail Line
    db.add(
        Anomaly(
            anomaly_code="ANM-SN-104", detected_at=now - timedelta(minutes=25),
            anomaly_type="suspected_leak", asset_type="pipeline", asset_id=pipes[9].id,
            asset_label=pipes[9].name, zone_id=z_south.id, severity="high", anomaly_score=0.84,
            evidence={"latest_pressure_bar": 1.25, "expected_pressure_bar": 2.3, "min_permitted_bar": 1.5, "sensor_code": "PS-05"},
            explanation="Tail-end line pressure fell to 1.25 bar against 2.30 bar baseline. Field inspection advised.",
            status="open",
        )
    )
    db.add(
        Alert(
            alert_code="ALT-SN-104", category="abnormal_pressure", severity="high",
            asset_type="pipeline", asset_id=pipes[9].id, asset_label=pipes[9].name, zone_id=z_south.id,
            title="Low Pressure Alert: High Ground & 4th Cross South Branch",
            description="Pressure sensor PS-05 recorded 1.25 bar (threshold min 1.50 bar).",
            supporting_measurements={"pressure_bar": 1.25, "min_bar": 1.5},
            acknowledgement_status="unacknowledged", resolution_status="open", triggered_at=now - timedelta(minutes=25),
        )
    )


def seed_initial_metadata(db: Session, *, preload_network: bool = True) -> None:
    """Seed RBAC roles/permissions, Shanthi Nagar geography, default settings, admin user, and network topology."""
    existing_perms = {p.code: p for p in db.scalars(select(Permission)).all()}
    for code, desc, module in PERMISSION_DEFINITIONS:
        if code not in existing_perms:
            perm = Permission(code=code, description=desc, module=module)
            db.add(perm)
            existing_perms[code] = perm
    db.flush()

    existing_roles = {r.slug: r for r in db.scalars(select(Role)).unique().all()}
    for slug, info in ROLE_MATRIX.items():
        role = existing_roles.get(slug)
        if not role:
            role = Role(slug=slug, name=info["name"], description=info["description"])
            db.add(role)
            db.flush()
            existing_roles[slug] = role
        role.permissions = [existing_perms[c] for c in info["permissions"]]
    db.flush()

    locality = db.scalar(
        select(Locality).where(
            Locality.country == "India",
            Locality.state == "Tamil Nadu",
            Locality.district == "Tirunelveli",
            Locality.city == "Tirunelveli",
            Locality.locality_name == "Palayamkottai",
            Locality.focus_area == "Shanthi Nagar",
        )
    )
    if not locality:
        locality = Locality(
            country="India",
            state="Tamil Nadu",
            district="Tirunelveli",
            city="Tirunelveli",
            locality_name="Palayamkottai",
            focus_area="Shanthi Nagar",
            center_lat=8.7205,
            center_lng=77.7440,
            default_zoom=15,
            is_active=True,
        )
        db.add(locality)
        db.flush()

    default_settings = {
        "command_policy": {
            "value": {
                "timeout_seconds": settings.COMMAND_TIMEOUT_SECONDS,
                "require_confirmation_for_physical": True,
            },
            "description": "Safety timeout and confirmation rules for hardware command execution.",
        },
        "retention_policy": {
            "value": {"raw_measurements_days": 90, "audit_logs_immutable": True},
            "description": "High-frequency telemetry retention and immutable audit log policy.",
        },
        "notification_channels": {
            "value": {"in_app": True, "email_enabled": False, "sms_enabled": False, "webhook_url": ""},
            "description": "Alert notification delivery channels.",
        },
    }
    for key, cfg in default_settings.items():
        if not db.get(SystemSetting, key):
            db.add(SystemSetting(key=key, value_json=cfg["value"], description=cfg["description"]))

    user_count = db.scalar(select(User.id).limit(1))
    if user_count is None:
        admin_user = User(
            username=settings.ADMIN_USERNAME,
            email=settings.ADMIN_EMAIL,
            full_name=settings.ADMIN_FULL_NAME,
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            is_active=True,
            last_login_at=utc_now(),
        )
        admin_user.roles = [existing_roles["system_administrator"]]
        db.add(admin_user)
        logger.info("Created bootstrap administrator user '%s'.", settings.ADMIN_USERNAME)

    if preload_network:
        seed_shanthi_nagar_network(db, locality)

    db.commit()
