from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import utc_now
from app.models.auth import User
from app.models.intelligence import Alert, NotificationRecord


def create_alert_and_notify(
    db: Session,
    *,
    category: str,
    severity: str,
    title: str,
    description: str,
    asset_type: Optional[str] = None,
    asset_id: Optional[int] = None,
    asset_label: Optional[str] = None,
    zone_id: Optional[int] = None,
    supporting_measurements: Optional[dict] = None,
) -> Alert:
    now = utc_now()
    code = f"ALT-{int(now.timestamp() * 1000)}"
    alert = Alert(
        alert_code=code,
        category=category,
        severity=severity,
        asset_type=asset_type,
        asset_id=asset_id,
        asset_label=asset_label,
        zone_id=zone_id,
        title=title,
        description=description,
        supporting_measurements=supporting_measurements or {},
        acknowledgement_status="unacknowledged",
        resolution_status="open",
        triggered_at=now,
    )
    db.add(alert)
    db.flush()

    # Fan out in-app notifications to active operators/admins
    active_users = db.scalars(select(User).where(User.is_active.is_(True))).unique().all()
    for usr in active_users:
        db.add(
            NotificationRecord(
                user_id=usr.id,
                alert_id=alert.id,
                channel="in_app",
                title=title,
                message=description,
                severity=severity,
                is_read=False,
                delivery_status="delivered",
            )
        )
    db.flush()
    return alert
