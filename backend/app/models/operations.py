from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class RouteConfiguration(Base, TimestampMixin):
    __tablename__ = "route_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    source_tank_id: Mapped[int] = mapped_column(ForeignKey("tanks.id", ondelete="RESTRICT"), nullable=False, index=True)
    destination_zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="RESTRICT"), nullable=False, index=True)
    pipeline_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    valve_sequence: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # [{valve_id, action, position_pct, delay_seconds}]
    target_pressure_min_bar: Mapped[float] = mapped_column(Float, nullable=False, default=1.5)
    target_pressure_max_bar: Mapped[float] = mapped_column(Float, nullable=False, default=3.5)
    target_flow_min_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    target_flow_max_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=500.0)
    route_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="primary")  # primary | temporary | permanent | scheduled | emergency
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="configured")  # configured | active | restored | disabled
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DistributionSchedule(Base, TimestampMixin):
    __tablename__ = "distribution_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True)
    source_tank_id: Mapped[int] = mapped_column(ForeignKey("tanks.id", ondelete="RESTRICT"), nullable=False, index=True)
    route_id: Mapped[Optional[int]] = mapped_column(ForeignKey("route_configurations.id", ondelete="SET NULL"), nullable=True)
    recurrence_type: Mapped[str] = mapped_column(String(32), nullable=False, default="daily")
    # daily | alternate_day | odd_date | even_date | weekdays | custom_range
    weekdays: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # [0..6] Mon=0
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    supply_start_time: Mapped[time] = mapped_column(Time, nullable=False)
    supply_end_time: Mapped[time] = mapped_column(Time, nullable=False)
    opening_valve_sequence: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    closing_valve_sequence: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    target_pressure_bar: Mapped[float] = mapped_column(Float, nullable=False, default=2.5)
    max_flow_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=400.0)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="scheduled")  # scheduled | active | paused | override | completed | missed
    last_executed_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ScheduleException(Base, TimestampMixin):
    __tablename__ = "schedule_exceptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[Optional[int]] = mapped_column(ForeignKey("distribution_schedules.id", ondelete="CASCADE"), nullable=True, index=True)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"), nullable=True)
    exception_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    exception_type: Mapped[str] = mapped_column(String(32), nullable=False)  # festival | maintenance | emergency_override | lockout
    override_start_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    override_end_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class AutomationRule(Base, TimestampMixin):
    __tablename__ = "automation_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(40), nullable=False)  # tank_fill | pressure_guard | scheduled_valve
    target_asset_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_asset_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    condition_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    action_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
