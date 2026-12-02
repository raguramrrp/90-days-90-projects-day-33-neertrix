from datetime import date, datetime, time
from typing import Any, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role_slugs: list[str] = Field(default_factory=lambda: ["read_only_analyst"])
    phone: Optional[str] = None


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    is_active: Optional[bool] = None
    role_slugs: Optional[list[str]] = None
    password: Optional[str] = Field(default=None, min_length=8)


class LocalityCreateRequest(BaseModel):
    country: str = "India"
    state: str = "Tamil Nadu"
    district: str = "Tirunelveli"
    city: str = "Tirunelveli"
    locality_name: str = "Palayamkottai"
    focus_area: str
    center_lat: float = Field(..., ge=-90, le=90)
    center_lng: float = Field(..., ge=-180, le=180)
    default_zoom: int = Field(default=15, ge=3, le=20)
    boundary_geojson: Optional[dict[str, Any]] = None


class ZoneCreateRequest(BaseModel):
    locality_id: int
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    ward_number: Optional[str] = None
    description: Optional[str] = None
    target_pressure_min_bar: float = Field(default=1.5, ge=0)
    target_pressure_max_bar: float = Field(default=3.5, gt=0)
    max_flow_lpm: Optional[float] = Field(default=None, gt=0)
    boundary_geojson: Optional[dict[str, Any]] = None
    center_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    center_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    verification_status: str = "verified"
    operational_status: str = "active"


class ZoneUpdateRequest(BaseModel):
    name: Optional[str] = None
    ward_number: Optional[str] = None
    description: Optional[str] = None
    target_pressure_min_bar: Optional[float] = Field(default=None, ge=0)
    target_pressure_max_bar: Optional[float] = Field(default=None, gt=0)
    max_flow_lpm: Optional[float] = Field(default=None, gt=0)
    verification_status: Optional[str] = None
    operational_status: Optional[str] = None
    is_active: Optional[bool] = None


class StreetCreateRequest(BaseModel):
    zone_id: int
    name: str = Field(..., min_length=2, max_length=140)
    street_code: Optional[str] = None
    household_count_estimate: int = Field(default=0, ge=0)
    geometry_geojson: Optional[dict[str, Any]] = None


class TankCreateRequest(BaseModel):
    tank_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    zone_id: Optional[int] = None
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    capacity_liters: float = Field(..., gt=0)
    min_operating_pct: float = Field(default=15.0, ge=0, le=100)
    max_safe_pct: float = Field(default=95.0, gt=0, le=100)
    low_level_threshold_pct: float = Field(default=25.0, ge=0, le=100)
    high_level_threshold_pct: float = Field(default=85.0, ge=0, le=100)
    auto_fill_start_pct: float = Field(default=30.0, ge=0, le=100)
    auto_fill_stop_pct: float = Field(default=88.0, ge=0, le=100)
    auto_control_enabled: bool = False
    overflow_protection_enabled: bool = True
    verification_status: str = "verified"


class TankUpdateRequest(BaseModel):
    name: Optional[str] = None
    zone_id: Optional[int] = None
    capacity_liters: Optional[float] = Field(default=None, gt=0)
    min_operating_pct: Optional[float] = Field(default=None, ge=0, le=100)
    max_safe_pct: Optional[float] = Field(default=None, gt=0, le=100)
    low_level_threshold_pct: Optional[float] = Field(default=None, ge=0, le=100)
    high_level_threshold_pct: Optional[float] = Field(default=None, ge=0, le=100)
    auto_fill_start_pct: Optional[float] = Field(default=None, ge=0, le=100)
    auto_fill_stop_pct: Optional[float] = Field(default=None, ge=0, le=100)
    auto_control_enabled: Optional[bool] = None
    overflow_protection_enabled: Optional[bool] = None
    is_active: Optional[bool] = None


class TankTelemetryRequest(BaseModel):
    level_pct: float = Field(..., ge=0, le=100)
    inlet_flow_lpm: Optional[float] = Field(default=None, ge=0)
    outlet_flow_lpm: Optional[float] = Field(default=None, ge=0)


class PumpCreateRequest(BaseModel):
    pump_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    tank_id: Optional[int] = None
    zone_id: Optional[int] = None
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    rated_power_kw: Optional[float] = Field(default=None, gt=0)
    max_flow_lpm: Optional[float] = Field(default=None, gt=0)
    vfd_supported: bool = False
    dry_run_protection_enabled: bool = True
    min_run_minutes: int = Field(default=5, ge=0)
    max_run_minutes: int = Field(default=180, gt=0)
    restart_delay_seconds: int = Field(default=120, ge=0)


class PumpOperateRequest(BaseModel):
    action: str = Field(..., pattern="^(start|stop|emergency_stop)$")
    confirm: bool = False
    idempotency_key: Optional[str] = None


class JunctionCreateRequest(BaseModel):
    junction_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    zone_id: Optional[int] = None
    junction_type: str = "tee"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    elevation_m: Optional[float] = None


class ValveCreateRequest(BaseModel):
    valve_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    zone_id: Optional[int] = None
    junction_id: Optional[int] = None
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    valve_type: str = Field(default="motorised", pattern="^(manual|motorised|prv)$")
    supports_position_control: bool = False
    auto_operation_enabled: bool = False


class ValveOperateRequest(BaseModel):
    action: str = Field(..., pattern="^(open|close|set_position)$")
    position_pct: Optional[float] = Field(default=None, ge=0, le=100)
    confirm: bool = False
    idempotency_key: Optional[str] = None


class PipelineCreateRequest(BaseModel):
    segment_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    zone_id: Optional[int] = None
    start_junction_id: Optional[int] = None
    end_junction_id: Optional[int] = None
    upstream_valve_id: Optional[int] = None
    downstream_valve_id: Optional[int] = None
    pipeline_role: str = Field(default="branch", pattern="^(main|branch)$")
    length_meters: float = Field(..., gt=0)
    diameter_mm: float = Field(..., gt=0)
    material: Optional[str] = None
    expected_pressure_bar: float = Field(default=2.5, gt=0)
    min_pressure_bar: float = Field(default=1.0, ge=0)
    max_pressure_bar: float = Field(default=4.5, gt=0)
    max_flow_lpm: float = Field(default=1000.0, gt=0)
    coordinates_geojson: list[list[float]] = Field(default_factory=list)


class SensorCreateRequest(BaseModel):
    sensor_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    sensor_type: str = Field(..., pattern="^(flow|pressure|level|quality)$")
    unit: str = Field(..., min_length=1, max_length=24)
    device_id: Optional[int] = None
    zone_id: Optional[int] = None
    pipeline_id: Optional[int] = None
    tank_id: Optional[int] = None
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    min_valid_value: Optional[float] = None
    max_valid_value: Optional[float] = None


class DeviceCreateRequest(BaseModel):
    device_uid: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(
        ...,
        pattern="^(flow_sensor|pressure_sensor|tank_level_sensor|household_meter|pump_controller|motorised_valve|gateway)$",
    )
    protocol: str = Field(default="mqtt", pattern="^(mqtt|modbus_tcp|modbus_rtu|http|plc_gateway)$")
    assigned_asset_type: Optional[str] = None
    assigned_asset_id: Optional[int] = None
    zone_id: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    connection_config: dict[str, Any] = Field(default_factory=dict)
    firmware_version: Optional[str] = None


class TelemetryIngestRequest(BaseModel):
    sensor_code: Optional[str] = None
    tank_code: Optional[str] = None
    meter_id: Optional[str] = None
    metric_type: str = Field(default="pressure", pattern="^(flow|pressure|level|velocity|household)$")
    value: float
    inlet_flow_lpm: Optional[float] = None
    outlet_flow_lpm: Optional[float] = None
    recorded_at: Optional[datetime] = None


class CommandAckRequest(BaseModel):
    device_uid: Optional[str] = None
    ack_state: str = Field(..., pattern="^(acknowledged|executing|confirmed|rejected|fault)$")
    confirmed_feedback: dict[str, Any] = Field(default_factory=dict)
    message: str = "Hardware feedback received"


class RouteCreateRequest(BaseModel):
    route_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=140)
    source_tank_id: int
    destination_zone_id: int
    pipeline_ids: list[int] = Field(default_factory=list)
    valve_sequence: list[dict[str, Any]] = Field(default_factory=list)
    target_pressure_min_bar: float = Field(default=1.5, ge=0)
    target_pressure_max_bar: float = Field(default=3.5, gt=0)
    target_flow_min_lpm: float = Field(default=10.0, ge=0)
    target_flow_max_lpm: float = Field(default=500.0, gt=0)
    route_mode: str = Field(default="primary", pattern="^(primary|temporary|permanent|scheduled|emergency)$")


class RouteAnalyzeRequest(BaseModel):
    source_tank_id: int
    destination_zone_id: int
    pipeline_ids: Optional[list[int]] = None
    target_flow_lpm: float = Field(default=100.0, gt=0)


class ScheduleCreateRequest(BaseModel):
    schedule_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=140)
    zone_id: int
    source_tank_id: int
    route_id: Optional[int] = None
    recurrence_type: str = Field(
        default="daily",
        pattern="^(daily|alternate_day|odd_date|even_date|weekdays|custom_range)$",
    )
    weekdays: list[int] = Field(default_factory=list)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    supply_start_time: time
    supply_end_time: time
    opening_valve_sequence: list[dict[str, Any]] = Field(default_factory=list)
    closing_valve_sequence: list[dict[str, Any]] = Field(default_factory=list)
    target_pressure_bar: float = Field(default=2.5, gt=0)
    max_flow_lpm: float = Field(default=400.0, gt=0)
    priority: int = Field(default=5, ge=1, le=10)


class ScheduleExceptionCreateRequest(BaseModel):
    schedule_id: Optional[int] = None
    zone_id: Optional[int] = None
    exception_date: date
    exception_type: str = Field(..., pattern="^(festival|maintenance|emergency_override|lockout)$")
    override_start_time: Optional[time] = None
    override_end_time: Optional[time] = None
    reason: str = Field(..., min_length=3)


class HouseholdCreateRequest(BaseModel):
    household_ref: str = Field(..., min_length=2, max_length=64)
    zone_id: int
    street_id: Optional[int] = None
    street_name: str = Field(..., min_length=2, max_length=140)
    occupant_label_protected: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_authorized: bool = False
    meter_id: str = Field(..., min_length=2, max_length=64)
    meter_type: str = "ultrasonic_smart"


class HouseholdReadingCreateRequest(BaseModel):
    cumulative_liters: float = Field(..., ge=0)
    flow_rate_lpm: Optional[float] = Field(default=None, ge=0)
    recorded_at: Optional[datetime] = None


class ComplaintCreateRequest(BaseModel):
    zone_id: Optional[int] = None
    area_name: str = Field(..., min_length=2, max_length=120)
    street_name: str = Field(..., min_length=2, max_length=140)
    household_ref: Optional[str] = None
    category: str = Field(
        ...,
        pattern="^(no_water_supply|low_water_pressure|water_leakage|pipe_burst|contaminated_water|irregular_water_supply|motor_pump_issue|household_meter_issue|other)$",
    )
    description: str = Field(..., min_length=5)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")


class ComplaintUpdateRequest(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(received|under_review|assigned|in_progress|resolved|reopened|rejected)$",
    )
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|critical)$")
    assigned_operator_id: Optional[int] = None
    resolution_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    linked_pipeline_id: Optional[int] = None


class MaintenanceCreateRequest(BaseModel):
    asset_type: str
    asset_id: int
    asset_label: str
    maintenance_type: str = Field(..., pattern="^(preventive|corrective|emergency|lockout)$")
    lockout_active: bool = False
    description: str = Field(..., min_length=3)
    scheduled_start: datetime
    scheduled_end: Optional[datetime] = None
