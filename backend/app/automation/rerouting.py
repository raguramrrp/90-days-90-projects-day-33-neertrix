from collections import deque
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.valve_safety import operate_valve
from app.core.exceptions import SafetyInterlockError
from app.models.auth import User
from app.models.geography import Zone
from app.models.infrastructure import Junction, Pipeline, Tank, Valve
from app.models.operations import RouteConfiguration
from app.services.audit_service import record_audit_log


def analyze_route_feasibility(
    db: Session,
    *,
    source_tank_id: int,
    destination_zone_id: int,
    pipeline_ids: Optional[list[int]] = None,
    target_flow_lpm: float = 100.0,
) -> dict[str, Any]:
    """
    Analyze registered network topology using graph traversal to check route feasibility,
    source water availability, pipeline capacity, pressure limits, valve availability,
    and supply impact on other zones.
    """
    tank = db.get(Tank, source_tank_id)
    zone = db.get(Zone, destination_zone_id)
    if not tank or not zone:
        raise SafetyInterlockError("Source tank or destination zone not found.")

    pipelines = db.scalars(select(Pipeline).where(Pipeline.is_active.is_(True))).all()
    valves = {v.id: v for v in db.scalars(select(Valve).where(Valve.is_active.is_(True))).all()}
    junctions = {j.id: j for j in db.scalars(select(Junction).where(Junction.is_active.is_(True))).all()}

    blocking_reasons: list[str] = []
    warnings: list[str] = []

    # 1. Source water availability
    source_water_ok = True
    if tank.current_level_pct is not None and tank.current_level_pct <= tank.min_operating_pct:
        source_water_ok = False
        blocking_reasons.append(
            f"Source tank {tank.name} level ({tank.current_level_pct:.1f}%) is at or below minimum operating threshold ({tank.min_operating_pct:.1f}%)."
        )
    elif tank.current_level_pct is None:
        warnings.append(f"Source tank {tank.name} level sensor has no recent telemetry.")

    # 2. Graph traversal / explicit pipeline path validation
    selected_pipes: list[Pipeline] = []
    if pipeline_ids:
        pipe_map = {p.id: p for p in pipelines}
        for pid in pipeline_ids:
            if pid not in pipe_map:
                blocking_reasons.append(f"Pipeline ID {pid} does not exist or is inactive.")
            else:
                selected_pipes.append(pipe_map[pid])
        # Verify topological adjacency when start/end junctions are defined
        for idx in range(len(selected_pipes) - 1):
            p1, p2 = selected_pipes[idx], selected_pipes[idx + 1]
            j1 = {p1.start_junction_id, p1.end_junction_id} - {None}
            j2 = {p2.start_junction_id, p2.end_junction_id} - {None}
            if j1 and j2 and not (j1 & j2):
                blocking_reasons.append(
                    f"Route discontinuity: pipeline {p1.segment_code} does not connect to {p2.segment_code}."
                )
    else:
        # Graph BFS from pipelines in tank's zone (or start junction) to pipelines serving destination_zone_id
        adj: dict[int, list[tuple[int, Pipeline]]] = {}
        for p in pipelines:
            if p.start_junction_id and p.end_junction_id and p.operational_status != "fault":
                adj.setdefault(p.start_junction_id, []).append((p.end_junction_id, p))
                adj.setdefault(p.end_junction_id, []).append((p.start_junction_id, p))

        start_pipes = [p for p in pipelines if p.zone_id == tank.zone_id or p.pipeline_role == "main"]
        target_pipe_ids = {p.id for p in pipelines if p.zone_id == destination_zone_id}
        found_path: list[Pipeline] = []
        for sp in start_pipes:
            if sp.id in target_pipe_ids:
                found_path = [sp]
                break
            if sp.end_junction_id and sp.end_junction_id in adj:
                queue = deque([(sp.end_junction_id, [sp])])
                visited = {sp.start_junction_id, sp.end_junction_id}
                while queue:
                    node, path = queue.popleft()
                    for nxt, pipe in adj.get(node, []):
                        new_path = path + [pipe]
                        if pipe.id in target_pipe_ids:
                            found_path = new_path
                            break
                        if nxt not in visited:
                            visited.add(nxt)
                            queue.append((nxt, new_path))
                    if found_path:
                        break
            if found_path:
                break
        selected_pipes = found_path
        if not selected_pipes:
            direct_zone_pipes = [p for p in pipelines if p.zone_id == destination_zone_id and p.operational_status != "fault"]
            selected_pipes = direct_zone_pipes
            if not selected_pipes:
                blocking_reasons.append(
                    f"No feasible connected pipeline path found from {tank.name} to zone '{zone.name}'."
                )

    # 3. Capacity, pressure limits, valve availability, and gradual transition sequence
    min_capacity = min((p.max_flow_lpm for p in selected_pipes), default=0.0)
    if selected_pipes and target_flow_lpm > min_capacity:
        blocking_reasons.append(
            f"Requested flow ({target_flow_lpm:.1f} L/min) exceeds route bottleneck capacity ({min_capacity:.1f} L/min)."
        )

    valve_sequence: list[dict[str, Any]] = []
    seen_valve_ids: set[int] = set()
    for pipe in selected_pipes:
        if pipe.operational_status == "fault":
            blocking_reasons.append(f"Pipeline {pipe.segment_code} is currently in fault status.")
        if pipe.max_pressure_bar < zone.target_pressure_min_bar:
            blocking_reasons.append(
                f"Pipeline {pipe.segment_code} max pressure ({pipe.max_pressure_bar:.2f} bar) is below destination zone min target ({zone.target_pressure_min_bar:.2f} bar)."
            )
        for vid in (pipe.upstream_valve_id, pipe.downstream_valve_id):
            if vid and vid not in seen_valve_ids:
                seen_valve_ids.add(vid)
                v = valves.get(vid)
                if not v:
                    blocking_reasons.append(f"Required valve ID {vid} is missing or inactive.")
                    continue
                if v.maintenance_lockout:
                    blocking_reasons.append(f"Required valve {v.valve_code} is under maintenance lockout.")
                if v.valve_type == "motorised" and v.connectivity_status != "online":
                    blocking_reasons.append(f"Motorised valve {v.valve_code} is disconnected.")
                # Gradual transition: 50% staging step if position control supported, then 100% open
                if v.valve_type in ("motorised", "prv"):
                    if v.supports_position_control and v.confirmed_state == "closed":
                        valve_sequence.append(
                            {
                                "valve_id": v.id,
                                "valve_code": v.valve_code,
                                "action": "set_position",
                                "position_pct": 50.0,
                                "stage": "gradual_open_50",
                            }
                        )
                    valve_sequence.append(
                        {
                            "valve_id": v.id,
                            "valve_code": v.valve_code,
                            "action": "open",
                            "position_pct": 100.0,
                            "stage": "open_full",
                        }
                    )

    # Check if other active zones share valves that would lose supply
    other_zones_impacted: list[str] = []
    other_active_zones = db.scalars(
        select(Zone).where(Zone.id != destination_zone_id, Zone.operational_status == "active")
    ).all()
    for oz in other_active_zones:
        oz_pipes = [p for p in pipelines if p.zone_id == oz.id]
        if oz_pipes and all(p.id in {sp.id for sp in selected_pipes} for p in oz_pipes):
            other_zones_impacted.append(oz.name)

    if other_zones_impacted:
        warnings.append(f"Shared route segments also serve active zone(s): {', '.join(other_zones_impacted)}.")

    feasible = len(blocking_reasons) == 0 and len(selected_pipes) > 0
    return {
        "feasible": feasible,
        "source_tank": {"id": tank.id, "code": tank.tank_code, "name": tank.name, "level_pct": tank.current_level_pct},
        "destination_zone": {"id": zone.id, "code": zone.code, "name": zone.name},
        "pipelines": [{"id": p.id, "segment_code": p.segment_code, "name": p.name, "max_flow_lpm": p.max_flow_lpm} for p in selected_pipes],
        "junctions_traversed": [
            junctions[jid].junction_code
            for p in selected_pipes
            for jid in (p.start_junction_id, p.end_junction_id)
            if jid and jid in junctions
        ],
        "recommended_valve_sequence": valve_sequence,
        "bottleneck_capacity_lpm": min_capacity,
        "source_water_ok": source_water_ok,
        "other_zones_impacted": other_zones_impacted,
        "warnings": warnings,
        "blocking_reasons": blocking_reasons,
        "expected_effect": (
            f"Supplies {zone.name} from {tank.name} via {len(selected_pipes)} segment(s) with gradual valve staging."
            if feasible
            else "Operation blocked until safety/topology issues are resolved."
        ),
    }


def execute_rerouting(
    db: Session,
    *,
    route: RouteConfiguration,
    user: Optional[User],
    confirm: bool,
) -> dict[str, Any]:
    analysis = analyze_route_feasibility(
        db,
        source_tank_id=route.source_tank_id,
        destination_zone_id=route.destination_zone_id,
        pipeline_ids=route.pipeline_ids or None,
        target_flow_lpm=route.target_flow_max_lpm,
    )
    if not analysis["feasible"]:
        raise SafetyInterlockError("; ".join(analysis["blocking_reasons"]), details={"analysis": analysis})
    if not confirm:
        return {"preview": True, "analysis": analysis, "executed_commands": []}

    sequence = route.valve_sequence or analysis["recommended_valve_sequence"]
    executed = []
    for step in sequence:
        valve = db.get(Valve, int(step["valve_id"]))
        if not valve:
            continue
        res = operate_valve(
            db,
            valve=valve,
            action=step["action"],
            position_pct=step.get("position_pct"),
            user=user,
            confirm=True,
        )
        cmd = res["command"]
        executed.append({"valve_code": valve.valve_code, "command_uid": cmd.command_uid, "state": cmd.state})
        if cmd.state in ("failed", "timed_out"):
            route.status = "configured"
            record_audit_log(
                db,
                user=user,
                category="rerouting",
                action="reroute_aborted",
                asset_type="route",
                asset_id=route.id,
                asset_label=route.name,
                outcome="failed",
                failure_reason=f"Aborted during valve {valve.valve_code} transition: {cmd.failure_reason}",
            )
            db.commit()
            raise SafetyInterlockError(
                f"Rerouting halted safely at valve {valve.valve_code}: {cmd.failure_reason}"
            )

    route.status = "active"
    zone = db.get(Zone, route.destination_zone_id)
    if zone:
        zone.operational_status = "active"
    record_audit_log(
        db,
        user=user,
        category="rerouting",
        action="execute_reroute",
        asset_type="route",
        asset_id=route.id,
        asset_label=route.name,
        requested_state={"route_mode": route.route_mode, "sequence": sequence},
        final_confirmed_state={"status": "active", "commands": executed},
        outcome="confirmed",
    )
    db.commit()
    return {"preview": False, "analysis": analysis, "executed_commands": executed}
