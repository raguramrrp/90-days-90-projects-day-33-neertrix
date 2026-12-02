from typing import Optional

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Locality(Base, TimestampMixin):
    __tablename__ = "localities"
    __table_args__ = (UniqueConstraint("country", "state", "district", "city", "locality_name", "focus_area", name="uq_locality_hierarchy"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    country: Mapped[str] = mapped_column(String(80), nullable=False, default="India")
    state: Mapped[str] = mapped_column(String(80), nullable=False, default="Tamil Nadu")
    district: Mapped[str] = mapped_column(String(80), nullable=False, default="Tirunelveli")
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="Tirunelveli")
    locality_name: Mapped[str] = mapped_column(String(100), nullable=False, default="Palayamkottai")
    focus_area: Mapped[str] = mapped_column(String(100), nullable=False, default="Shanthi Nagar")
    center_lat: Mapped[float] = mapped_column(Float, nullable=False, default=8.7205)
    center_lng: Mapped[float] = mapped_column(Float, nullable=False, default=77.7440)
    default_zoom: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    boundary_geojson: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    zones: Mapped[list["Zone"]] = relationship("Zone", back_populates="locality", cascade="all, delete-orphan")


class Zone(Base, TimestampMixin):
    __tablename__ = "zones"
    __table_args__ = (UniqueConstraint("locality_id", "code", name="uq_zone_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    ward_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_pressure_min_bar: Mapped[float] = mapped_column(Float, nullable=False, default=1.5)
    target_pressure_max_bar: Mapped[float] = mapped_column(Float, nullable=False, default=3.5)
    max_flow_lpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    boundary_geojson: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    center_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    center_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unconfigured")
    operational_status: Mapped[str] = mapped_column(String(32), nullable=False, default="inactive")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    locality: Mapped[Locality] = relationship("Locality", back_populates="zones")
    streets: Mapped[list["Street"]] = relationship("Street", back_populates="zone", cascade="all, delete-orphan")


class Street(Base, TimestampMixin):
    __tablename__ = "streets"
    __table_args__ = (UniqueConstraint("zone_id", "name", name="uq_street_zone_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    street_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    geometry_geojson: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    household_count_estimate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    zone: Mapped[Zone] = relationship("Zone", back_populates="streets")
