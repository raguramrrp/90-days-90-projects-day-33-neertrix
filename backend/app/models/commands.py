from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class Command(Base, TimestampMixin):
    __tablename__ = "commands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    command_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True, nullable=True, index=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # valve | pump | route | emergency_stop
    target_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)  # open | close | set_position | start | stop | emergency_stop
    requested_payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    safety_checks: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    state: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    # pending | sent | acknowledged | executing | confirmed | failed | timed_out | cancelled
    requested_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    timeout_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CommandAcknowledgement(Base, TimestampMixin):
    __tablename__ = "command_acknowledgements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    command_id: Mapped[int] = mapped_column(ForeignKey("commands.id", ondelete="CASCADE"), nullable=False, index=True)
    device_uid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    ack_state: Mapped[str] = mapped_column(String(32), nullable=False)  # acknowledged | executing | confirmed | rejected | fault
    confirmed_feedback: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
