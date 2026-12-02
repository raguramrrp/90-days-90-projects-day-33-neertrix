from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class Tank(Base, TimestampMixin):
    __tablename__ = "tanks"
    __table_args__ = (
        CheckConstraint("capacity_liters > 0", name="ck_tank_capacity_pos"),
        CheckConstraint("min_operating_pct >= 0 AND min_operating_pct <= 100", name="ck_tank_min_pct"),
        CheckConstraint("max_safe_pct > 0 AND max_safe_pct <= 100", name="ck_tank_max_pct"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tank_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    capacity_liters: Mapped[float] = mapped_column(Float, nullable=False)
    current_level_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_volume_liters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_operating_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    max_safe_pct: Mapped[float] = mapped_column(Float, nullable=False, default=95.0)
    low_level_threshold_pct: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    high_level_threshold_pct: Mapped[float] = mapped_column(Float, nullable=False, default=85.0)
    auto_fill_start_pct: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    auto_fill_stop_pct: Mapped[float] = mapped_column(Float, nullable=False, default=88.0)
    auto_control_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    overflow_protection_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    inlet_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    outlet_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sensor_status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")
    last_telemetry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="verified")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Pump(Base, TimestampMixin):
    __tablename__ = "pumps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pump_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    tank_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tanks.id", ondelete="SET NULL"), nullable=True, index=True)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    rated_power_kw: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vfd_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confirmed_state: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    desired_state: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    connectivity_status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")
    fault_state: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    dry_run_protection_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_run_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_run_minutes: Mapped[int] = mapped_column(Integer, default=180, nullable=False)
    restart_delay_seconds: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    last_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    maintenance_lockout: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Junction(Base, TimestampMixin):
    __tablename__ = "junctions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    junction_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    junction_type: Mapped[str] = mapped_column(String(40), nullable=False, default="tee")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Valve(Base, TimestampMixin):
    __tablename__ = "valves"
    __table_args__ = (
        CheckConstraint("confirmed_position_pct IS NULL OR (confirmed_position_pct >= 0 AND confirmed_position_pct <= 100)", name="ck_valve_conf_pos"),
        CheckConstraint("desired_position_pct IS NULL OR (desired_position_pct >= 0 AND desired_position_pct <= 100)", name="ck_valve_des_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    valve_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    junction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("junctions.id", ondelete="SET NULL"), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    valve_type: Mapped[str] = mapped_column(String(32), nullable=False, default="motorised")  # manual | motorised | prv
    supports_position_control: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confirmed_state: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")  # open | closed | partial | unknown
    desired_state: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    confirmed_position_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    desired_position_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    upstream_pressure_bar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    downstream_pressure_bar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    connectivity_status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")
    controller_feedback: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    fault_state: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    last_operation_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    auto_operation_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    maintenance_lockout: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Pipeline(Base, TimestampMixin):
    __tablename__ = "pipelines"
    __table_args__ = (
        CheckConstraint("length_meters > 0", name="ck_pipeline_len_pos"),
        CheckConstraint("diameter_mm > 0", name="ck_pipeline_diam_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    segment_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    start_junction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("junctions.id", ondelete="SET NULL"), nullable=True)
    end_junction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("junctions.id", ondelete="SET NULL"), nullable=True)
    upstream_valve_id: Mapped[Optional[int]] = mapped_column(ForeignKey("valves.id", ondelete="SET NULL"), nullable=True)
    downstream_valve_id: Mapped[Optional[int]] = mapped_column(ForeignKey("valves.id", ondelete="SET NULL"), nullable=True)
    pipeline_role: Mapped[str] = mapped_column(String(32), nullable=False, default="branch")  # main | branch
    length_meters: Mapped[float] = mapped_column(Float, nullable=False)
    diameter_mm: Mapped[float] = mapped_column(Float, nullable=False)
    material: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expected_pressure_bar: Mapped[float] = mapped_column(Float, nullable=False, default=2.5)
    min_pressure_bar: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    max_pressure_bar: Mapped[float] = mapped_column(Float, nullable=False, default=4.5)
    max_flow_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=1000.0)
    coordinates_geojson: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # [[lng, lat], ...]
    operational_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unconfigured")  # normal | attention | fault | isolated | unconfigured
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="verified")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Device(Base, TimestampMixin):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # flow_sensor | pressure_sensor | tank_level_sensor | household_meter | pump_controller | motorised_valve | gateway
    protocol: Mapped[str] = mapped_column(String(32), nullable=False, default="mqtt")  # mqtt | modbus_tcp | modbus_rtu | http | local_plc
    assigned_asset_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    assigned_asset_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    connection_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # host, port, unit_id, topic, registers (NO plaintext secrets)
    health_status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")  # online | degraded | disconnected | fault
    firmware_version: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    last_communication_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_reading_summary: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Sensor(Base, TimestampMixin):
    __tablename__ = "sensors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sensor_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # flow | pressure | level | quality
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    pipeline_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pipelines.id", ondelete="SET NULL"), nullable=True, index=True)
    tank_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tanks.id", ondelete="SET NULL"), nullable=True, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    min_valid_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_valid_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latest_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    health_status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")
    last_reading_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
