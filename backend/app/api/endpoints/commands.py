from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.valve_safety import operate_valve
from app.database.session import get_db
from app.devices.command_service import apply_command_confirmation, cancel_command
from app.models.auth import User
from app.models.commands import Command, CommandAcknowledgement
from app.models.infrastructure import Valve
from app.schemas.common import CommandAckRequest, ValveOperateRequest
from app.security.rbac import require_permissions

router = APIRouter(prefix="/commands", tags=["Valve & Hardware Commands"])


@router.get("")
def list_commands(
    target_type: str | None = None,
    state: str | None = None,
    limit: int = 50,
    _: User = Depends(require_permissions("assets.read")),
    db: Session = Depends(get_db),
):
    q = select(Command).order_by(Command.created_at.desc()).limit(min(limit, 200))
    if target_type:
        q = q.where(Command.target_type == target_type)
    if state:
        q = q.where(Command.state == state)
    cmds = db.scalars(q).all()
    return [
        {
            "id": c.id,
            "command_uid": c.command_uid,
            "target_type": c.target_type,
            "target_id": c.target_id,
            "action": c.action,
            "requested_payload": c.requested_payload,
            "safety_checks": c.safety_checks,
            "state": c.state,
            "failure_reason": c.failure_reason,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "confirmed_at": c.confirmed_at.isoformat() if c.confirmed_at else None,
        }
        for c in cmds
    ]


@router.post("/valves/{valve_id}/operate")
def operate_valve_endpoint(
    valve_id: int,
    payload: ValveOperateRequest,
    current_user: User = Depends(require_permissions("valve.operate")),
    db: Session = Depends(get_db),
):
    valve = db.get(Valve, valve_id)
    if not valve:
        raise HTTPException(status_code=404, detail="Valve not found.")
    res = operate_valve(
        db,
        valve=valve,
        action=payload.action,
        position_pct=payload.position_pct,
        user=current_user,
        confirm=payload.confirm,
        idempotency_key=payload.idempotency_key,
    )
    cmd = res["command"]
    return {
        "preview": res["preview"],
        "command_preview": res["command_preview"],
        "command": {
            "command_uid": cmd.command_uid,
            "state": cmd.state,
            "failure_reason": cmd.failure_reason,
        } if cmd else None,
    }


@router.post("/{command_uid}/acknowledge")
def acknowledge_command(
    command_uid: str,
    payload: CommandAckRequest,
    current_user: User = Depends(require_permissions("devices.manage")),
    db: Session = Depends(get_db),
):
    cmd = db.scalar(select(Command).where(Command.command_uid == command_uid))
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found.")
    if payload.ack_state == "confirmed":
        apply_command_confirmation(
            db,
            cmd=cmd,
            device_uid=payload.device_uid,
            confirmed_feedback=payload.confirmed_feedback,
            message=payload.message,
            user=current_user,
        )
    elif payload.ack_state in ("rejected", "fault"):
        cmd.state = "failed"
        cmd.failure_reason = payload.message
        db.add(
            CommandAcknowledgement(
                command_id=cmd.id,
                device_uid=payload.device_uid,
                ack_state=payload.ack_state,
                confirmed_feedback=payload.confirmed_feedback,
                message=payload.message,
                received_at=cmd.created_at,
            )
        )
    else:
        cmd.state = payload.ack_state
    db.commit()
    return {"command_uid": cmd.command_uid, "state": cmd.state}


@router.post("/{command_uid}/cancel")
def cancel_pending_command(
    command_uid: str,
    current_user: User = Depends(require_permissions("valve.operate")),
    db: Session = Depends(get_db),
):
    cmd = db.scalar(select(Command).where(Command.command_uid == command_uid))
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found.")
    cancel_command(db, cmd=cmd, user=current_user, reason="Cancelled by operator.")
    db.commit()
    return {"command_uid": cmd.command_uid, "state": cmd.state}
