from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class AuditLog(Base):
    """Immutable audit log record. Application layer prohibits updates/deletes."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    username: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # valve_operation | motor_operation | rerouting | schedule_change | pressure_target | device_event | user_action | complaint | asset_config | system_setting
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    asset_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    asset_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    asset_label: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    previous_state: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    requested_state: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    final_confirmed_state: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    command_uid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    device_acknowledgement: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="recorded")  # recorded | confirmed | failed | blocked | cancelled
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class SystemSetting(Base, TimestampMixin):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
