from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class Household(Base, TimestampMixin):
    __tablename__ = "households"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    household_ref: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="RESTRICT"), nullable=False, index=True)
    street_id: Mapped[Optional[int]] = mapped_column(ForeignKey("streets.id", ondelete="SET NULL"), nullable=True, index=True)
    street_name: Mapped[str] = mapped_column(String(140), nullable=False)
    occupant_label_protected: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)  # Exposed only to authorised roles
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    location_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class HouseholdMeter(Base, TimestampMixin):
    __tablename__ = "household_meters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    meter_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    meter_type: Mapped[str] = mapped_column(String(40), nullable=False, default="ultrasonic_smart")
    current_reading_liters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    previous_reading_liters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")  # active | inactive | disconnected | fault
    last_reading_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
