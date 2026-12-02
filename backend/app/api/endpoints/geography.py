import csv
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.auth import User
from app.models.geography import Locality, Street, Zone
from app.models.infrastructure import Junction, Pipeline, Tank, Valve
from app.schemas.common import (
    LocalityCreateRequest,
    StreetCreateRequest,
    ZoneCreateRequest,
    ZoneUpdateRequest,
)
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/geography", tags=["Geography & Verified Network Import"])


@router.get("/localities")
def list_localities(_: User = Depends(require_permissions("assets.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Locality).order_by(Locality.id)).all()
    return [
        {
            "id": loc.id,
            "country": loc.country,
            "state": loc.state,
            "district": loc.district,
            "city": loc.city,
            "locality_name": loc.locality_name,
            "focus_area": loc.focus_area,
            "center_lat": loc.center_lat,
            "center_lng": loc.center_lng,
            "default_zoom": loc.default_zoom,
            "is_active": loc.is_active,
            "display_label": f"{loc.focus_area} - {loc.locality_name}",
            "breadcrumb": f"{loc.city} Corporation / {loc.locality_name} / {loc.focus_area}",
        }
        for loc in rows
    ]


@router.post("/localities", status_code=201)
def create_locality(
    payload: LocalityCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    loc = Locality(**payload.model_dump())
    db.add(loc)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        category="asset_config",
        action="create_locality",
        asset_type="locality",
        asset_id=loc.id,
        asset_label=f"{loc.focus_area} ({loc.locality_name})",
        outcome="confirmed",
    )
    db.commit()
    return {"id": loc.id, "focus_area": loc.focus_area}


@router.get("/zones")
def list_zones(
    locality_id: int | None = None,
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    q = select(Zone).order_by(Zone.id)
    if locality_id:
        q = q.where(Zone.locality_id == locality_id)
    zones = db.scalars(q).all()
    return [
        {
            "id": z.id,
            "locality_id": z.locality_id,
            "code": z.code,
            "name": z.name,
            "ward_number": z.ward_number,
            "description": z.description,
            "target_pressure_min_bar": z.target_pressure_min_bar,
            "target_pressure_max_bar": z.target_pressure_max_bar,
            "max_flow_lpm": z.max_flow_lpm,
            "boundary_geojson": z.boundary_geojson,
            "center_lat": z.center_lat,
            "center_lng": z.center_lng,
            "verification_status": z.verification_status,
            "operational_status": z.operational_status,
            "is_active": z.is_active,
        }
        for z in zones
    ]


@router.post("/zones", status_code=201)
def create_zone(
    payload: ZoneCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if not db.get(Locality, payload.locality_id):
        raise HTTPException(status_code=404, detail="Locality not found.")
    if payload.target_pressure_min_bar >= payload.target_pressure_max_bar:
        raise HTTPException(status_code=400, detail="Minimum target pressure must be less than maximum.")
    z = Zone(**payload.model_dump())
    db.add(z)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        category="asset_config",
        action="create_zone",
        asset_type="zone",
        asset_id=z.id,
        asset_label=f"{z.name} ({z.code})",
        outcome="confirmed",
    )
    db.commit()
    return {"id": z.id, "code": z.code, "name": z.name}


@router.patch("/zones/{zone_id}")
def update_zone(
    zone_id: int,
    payload: ZoneUpdateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    z = db.get(Zone, zone_id)
    if not z:
        raise HTTPException(status_code=404, detail="Zone not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(z, k, v)
    record_audit_log(
        db,
        user=current_user,
        category="asset_config",
        action="update_zone",
        asset_type="zone",
        asset_id=z.id,
        asset_label=z.name,
        outcome="confirmed",
    )
    db.commit()
    return {"id": z.id, "updated": True}


@router.delete("/zones/{zone_id}")
def delete_zone(
    zone_id: int,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    z = db.get(Zone, zone_id)
    if not z:
        raise HTTPException(status_code=404, detail="Zone not found.")
    label = z.name
    db.delete(z)
    record_audit_log(
        db,
        user=current_user,
        category="asset_config",
        action="delete_zone",
        asset_type="zone",
        asset_id=zone_id,
        asset_label=label,
        outcome="confirmed",
    )
    db.commit()
    return {"deleted": True}


@router.get("/streets")
def list_streets(
    zone_id: int | None = None,
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    q = select(Street).order_by(Street.id)
    if zone_id:
        q = q.where(Street.zone_id == zone_id)
    return [
        {
            "id": s.id,
            "zone_id": s.zone_id,
            "name": s.name,
            "street_code": s.street_code,
            "household_count_estimate": s.household_count_estimate,
            "is_active": s.is_active,
        }
        for s in db.scalars(q).all()
    ]


@router.post("/streets", status_code=201)
def create_street(
    payload: StreetCreateRequest,
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    if not db.get(Zone, payload.zone_id):
        raise HTTPException(status_code=404, detail="Zone not found.")
    st = Street(**payload.model_dump())
    db.add(st)
    db.commit()
    return {"id": st.id, "name": st.name}


@router.delete("/streets/{street_id}")
def delete_street(
    street_id: int,
    _: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    st = db.get(Street, street_id)
    if not st:
        raise HTTPException(status_code=404, detail="Street not found.")
    db.delete(st)
    db.commit()
    return {"deleted": True}


@router.post("/import/geojson")
async def import_verified_geojson(
    locality_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    """Import verified GeoJSON zones, tanks, valves, junctions, and pipeline features."""
    if not db.get(Locality, locality_id):
        raise HTTPException(status_code=404, detail="Locality not found.")
    raw = await file.read()
    try:
        geo = json.loads(raw.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON/GeoJSON file.")

    if geo.get("type") != "FeatureCollection" or not isinstance(geo.get("features"), list):
        raise HTTPException(status_code=400, detail="GeoJSON must be a FeatureCollection.")

    imported = {"zones": 0, "tanks": 0, "valves": 0, "junctions": 0, "pipelines": 0}
    for feat in geo["features"]:
        props: dict[str, Any] = feat.get("properties") or {}
        geom: dict[str, Any] = feat.get("geometry") or {}
        kind = str(props.get("asset_type", "")).lower()
        gtype = geom.get("type")
        coords = geom.get("coordinates")

        if kind == "zone" and gtype in ("Polygon", "MultiPolygon"):
            code = str(props.get("code") or props.get("name", "ZONE"))[:40]
            if not db.scalar(select(Zone).where(Zone.locality_id == locality_id, Zone.code == code)):
                db.add(
                    Zone(
                        locality_id=locality_id,
                        code=code,
                        name=str(props.get("name", code)),
                        ward_number=props.get("ward_number"),
                        boundary_geojson=geom,
                        verification_status="verified",
                        operational_status="active",
                    )
                )
                imported["zones"] += 1
        elif kind == "tank" and gtype == "Point" and isinstance(coords, list) and len(coords) >= 2:
            tcode = str(props.get("code") or props.get("tank_code", f"TNK-{imported['tanks']+1}"))[:40]
            if not db.scalar(select(Tank).where(Tank.tank_code == tcode)):
                db.add(
                    Tank(
                        tank_code=tcode,
                        name=str(props.get("name", tcode)),
                        longitude=float(coords[0]),
                        latitude=float(coords[1]),
                        capacity_liters=float(props.get("capacity_liters", 50000)),
                        verification_status="verified",
                    )
                )
                imported["tanks"] += 1
        elif kind == "valve" and gtype == "Point" and isinstance(coords, list) and len(coords) >= 2:
            vcode = str(props.get("code") or props.get("valve_code", f"VLV-{imported['valves']+1}"))[:40]
            if not db.scalar(select(Valve).where(Valve.valve_code == vcode)):
                db.add(
                    Valve(
                        valve_code=vcode,
                        name=str(props.get("name", vcode)),
                        longitude=float(coords[0]),
                        latitude=float(coords[1]),
                        valve_type=str(props.get("valve_type", "motorised")),
                    )
                )
                imported["valves"] += 1
        elif kind == "junction" and gtype == "Point" and isinstance(coords, list) and len(coords) >= 2:
            jcode = str(props.get("code") or f"JNC-{imported['junctions']+1}")[:40]
            if not db.scalar(select(Junction).where(Junction.junction_code == jcode)):
                db.add(
                    Junction(
                        junction_code=jcode,
                        name=str(props.get("name", jcode)),
                        longitude=float(coords[0]),
                        latitude=float(coords[1]),
                    )
                )
                imported["junctions"] += 1
        elif kind == "pipeline" and gtype == "LineString" and isinstance(coords, list) and len(coords) >= 2:
            pcode = str(props.get("code") or props.get("segment_code", f"PIPE-{imported['pipelines']+1}"))[:40]
            if not db.scalar(select(Pipeline).where(Pipeline.segment_code == pcode)):
                db.add(
                    Pipeline(
                        segment_code=pcode,
                        name=str(props.get("name", pcode)),
                        pipeline_role=str(props.get("pipeline_role", "branch")),
                        length_meters=float(props.get("length_meters", 100.0)),
                        diameter_mm=float(props.get("diameter_mm", 150.0)),
                        material=props.get("material"),
                        coordinates_geojson=coords,
                        operational_status="normal",
                        verification_status="verified",
                    )
                )
                imported["pipelines"] += 1

    record_audit_log(
        db,
        user=current_user,
        category="asset_config",
        action="import_geojson",
        asset_type="locality",
        asset_id=locality_id,
        asset_label=file.filename,
        final_confirmed_state=imported,
        outcome="confirmed",
    )
    db.commit()
    return {"imported": imported}


@router.post("/import/csv")
async def import_verified_csv(
    locality_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_permissions("assets.manage")),
    db: Session = Depends(get_db),
):
    """Import verified CSV infrastructure assets (tanks, valves, junctions)."""
    if not db.get(Locality, locality_id):
        raise HTTPException(status_code=404, detail="Locality not found.")
    raw = await file.read()
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid CSV encoding.")

    imported = {"tanks": 0, "valves": 0, "junctions": 0}
    for row in reader:
        kind = (row.get("asset_type") or "").strip().lower()
        code = (row.get("code") or "").strip()
        name = (row.get("name") or code).strip()
        if not code or not row.get("latitude") or not row.get("longitude"):
            continue
        lat = float(row["latitude"])
        lng = float(row["longitude"])
        if kind == "tank" and not db.scalar(select(Tank).where(Tank.tank_code == code)):
            db.add(
                Tank(
                    tank_code=code,
                    name=name,
                    latitude=lat,
                    longitude=lng,
                    capacity_liters=float(row.get("capacity_liters") or 50000),
                    verification_status="verified",
                )
            )
            imported["tanks"] += 1
        elif kind == "valve" and not db.scalar(select(Valve).where(Valve.valve_code == code)):
            db.add(
                Valve(
                    valve_code=code,
                    name=name,
                    latitude=lat,
                    longitude=lng,
                    valve_type=(row.get("valve_type") or "motorised").strip(),
                )
            )
            imported["valves"] += 1
        elif kind == "junction" and not db.scalar(select(Junction).where(Junction.junction_code == code)):
            db.add(Junction(junction_code=code, name=name, latitude=lat, longitude=lng))
            imported["junctions"] += 1

    record_audit_log(
        db,
        user=current_user,
        category="asset_config",
        action="import_csv",
        asset_type="locality",
        asset_id=locality_id,
        asset_label=file.filename,
        final_confirmed_state=imported,
        outcome="confirmed",
    )
    db.commit()
    return {"imported": imported}
