from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import utc_now
from app.models.audit import AuditLog, SystemSetting
from app.models.auth import User


def record_audit_log(
    db: Session,
    *,
    user: Optional[User],
    category: str,
    action: str,
    asset_type: Optional[str] = None,
    asset_id: Optional[Any] = None,
    asset_label: Optional[str] = None,
    previous_state: Optional[dict] = None,
    requested_state: Optional[dict] = None,
    final_confirmed_state: Optional[dict] = None,
    command_uid: Optional[str] = None,
    device_acknowledgement: Optional[str] = None,
    outcome: str = "recorded",
    failure_reason: Optional[str] = None,
) -> AuditLog:
    """Append an immutable audit log record."""
    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        category=category,
        action=action,
        asset_type=asset_type,
        asset_id=str(asset_id) if asset_id is not None else None,
        asset_label=asset_label,
        previous_state=previous_state,
        requested_state=requested_state,
        final_confirmed_state=final_confirmed_state,
        command_uid=command_uid,
        device_acknowledgement=device_acknowledgement,
        outcome=outcome,
        failure_reason=failure_reason,
        recorded_at=utc_now(),
    )
    db.add(entry)
    db.flush()
    return entry


def get_system_setting(db: Session, key: str, default: Optional[dict] = None) -> dict:
    setting = db.get(SystemSetting, key)
    if not setting or not isinstance(setting.value_json, dict):
        return default or {}
    return setting.value_json
