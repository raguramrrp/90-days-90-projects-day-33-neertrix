from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.rerouting import analyze_route_feasibility, execute_rerouting
from app.database.session import get_db
from app.models.auth import User
from app.models.operations import RouteConfiguration
from app.schemas.common import RouteAnalyzeRequest, RouteCreateRequest
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/rerouting", tags=["Water Rerouting"])


@router.get("/routes")
def list_routes(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    return [
        {
            "id": r.id, "route_code": r.route_code, "name": r.name,
            "source_tank_id": r.source_tank_id, "destination_zone_id": r.destination_zone_id,
            "pipeline_ids": r.pipeline_ids, "valve_sequence": r.valve_sequence,
            "target_pressure_min_bar": r.target_pressure_min_bar,
            "target_pressure_max_bar": r.target_pressure_max_bar,
            "target_flow_min_lpm": r.target_flow_min_lpm,
            "target_flow_max_lpm": r.target_flow_max_lpm,
            "route_mode": r.route_mode, "status": r.status,
        }
        for r in db.scalars(select(RouteConfiguration).order_by(RouteConfiguration.id)).all()
    ]


@router.post("/routes", status_code=201)
def create_route(
    payload: RouteCreateRequest,
    current_user: User = Depends(require_permissions("rerouting.execute")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(RouteConfiguration).where(RouteConfiguration.route_code == payload.route_code)):
        raise HTTPException(status_code=409, detail="Route code already exists.")
    route = RouteConfiguration(**payload.model_dump())
    db.add(route)
    db.flush()
    record_audit_log(
        db, user=current_user, category="rerouting", action="create_route",
        asset_type="route", asset_id=route.id, asset_label=route.name, outcome="confirmed",
    )
    db.commit()
    return {"id": route.id, "route_code": route.route_code}


@router.post("/analyze")
def analyze_route(
    payload: RouteAnalyzeRequest,
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    return analyze_route_feasibility(
        db,
        source_tank_id=payload.source_tank_id,
        destination_zone_id=payload.destination_zone_id,
        pipeline_ids=payload.pipeline_ids,
        target_flow_lpm=payload.target_flow_lpm,
    )


@router.post("/routes/{route_id}/execute")
def execute_route(
    route_id: int,
    confirm: bool = False,
    current_user: User = Depends(require_permissions("rerouting.execute")),
    db: Session = Depends(get_db),
):
    route = db.get(RouteConfiguration, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route configuration not found.")
    return execute_rerouting(db, route=route, user=current_user, confirm=confirm)


@router.post("/routes/{route_id}/restore")
def restore_route(
    route_id: int,
    current_user: User = Depends(require_permissions("rerouting.execute")),
    db: Session = Depends(get_db),
):
    route = db.get(RouteConfiguration, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route configuration not found.")
    route.status = "restored"
    record_audit_log(
        db, user=current_user, category="rerouting", action="restore_route",
        asset_type="route", asset_id=route.id, asset_label=route.name, outcome="confirmed",
    )
    db.commit()
    return {"id": route.id, "status": route.status}
