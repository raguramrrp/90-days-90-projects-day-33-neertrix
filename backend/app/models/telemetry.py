from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Measurement(Base):
    __tablename__ = "measurements"
    __table_args__ = (
        Index("ix_measurements_sensor_time", "sensor_id", "recorded_at"),
        Index("ix_measurements_pipeline_time", "pipeline_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[Optional[int]] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    pipeline_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pipelines.id", ondelete="SET NULL"), nullable=True, index=True)
    metric_type: Mapped[str] = mapped_column(String(32), nullable=False)  # flow | pressure | velocity
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(24), nullable=False, default="valid")  # valid | suspect | out_of_range
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class TankReading(Base):
    __tablename__ = "tank_readings"
    __table_args__ = (Index("ix_tank_readings_tank_time", "tank_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tank_id: Mapped[int] = mapped_column(ForeignKey("tanks.id", ondelete="CASCADE"), nullable=False, index=True)
    level_pct: Mapped[float] = mapped_column(Float, nullable=False)
    volume_liters: Mapped[float] = mapped_column(Float, nullable=False)
    inlet_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    outlet_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class HouseholdReading(Base):
    __tablename__ = "household_readings"
    __table_args__ = (Index("ix_household_readings_meter_time", "meter_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    meter_id: Mapped[int] = mapped_column(ForeignKey("household_meters.id", ondelete="CASCADE"), nullable=False, index=True)
    cumulative_liters: Mapped[float] = mapped_column(Float, nullable=False)
    delta_liters: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    flow_rate_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
