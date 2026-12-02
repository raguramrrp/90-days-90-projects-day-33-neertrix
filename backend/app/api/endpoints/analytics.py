from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.analytics.reports import build_analytics_summary, export_analytics_csv, export_analytics_pdf
from app.database.session import get_db
from app.models.auth import User
from app.security.rbac import require_permissions

router = APIRouter(prefix="/analytics", tags=["Analytics & Exports"])


@router.get("/summary")
def analytics_summary(
    days: int = 7,
    zone_id: Optional[int] = None,
    _: User = Depends(require_permissions("analytics.read")),
    db: Session = Depends(get_db),
):
    return build_analytics_summary(db, days=max(1, min(days, 365)), zone_id=zone_id)


@router.get("/export/csv")
def export_csv(
    days: int = 7,
    zone_id: Optional[int] = None,
    _: User = Depends(require_permissions("analytics.read")),
    db: Session = Depends(get_db),
):
    data = export_analytics_csv(db, days=max(1, min(days, 365)), zone_id=zone_id)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="neertrix_analytics_report.csv"'},
    )


@router.get("/export/pdf")
def export_pdf(
    days: int = 7,
    zone_id: Optional[int] = None,
    _: User = Depends(require_permissions("analytics.read")),
    db: Session = Depends(get_db),
):
    data = export_analytics_pdf(db, days=max(1, min(days, 365)), zone_id=zone_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="neertrix_analytics_report.pdf"'},
    )
