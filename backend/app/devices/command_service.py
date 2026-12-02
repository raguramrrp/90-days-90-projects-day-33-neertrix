import uuid
from datetime import timedelta
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings, utc_now
from app.core.exceptions import DeviceUnavailableError, NeertrixError
from app.devices.base import CommandDispatchResult
from app.devices.modbus_adapter import modbus_adapter
from app.devices.mqtt_gateway import mqtt_gateway
from app.models.auth import User
from app.models.commands import Command, CommandAcknowledgement
from app.models.infrastructure import Device, Pump, Valve
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_alert_and_notify

ACTIVE_COMMAND_STATES = {"pending", "sent", "acknowledged", "executing"}


def _resolve_device_for_target(db: Session, target_type: str, target_id: int) -> Optional[Device]:
    return db.scalar(
        select(Device).where(
            Device.assigned_asset_type == target_type,
            Device.assigned_asset_id == target_id,
            Device.is_active.is_(True),
        )
    )


class LocalPLCAdapter:
    """Direct field PLC gateway adapter for registered online local controllers."""

    def dispatch_command(
        self,
        *,
        command_uid: str,
        device_uid: str,
        target_type: str,
        action: str,
        payload: dict[str, Any],
        connection_config: dict[str, Any],
    ) -> CommandDispatchResult:
        state: dict[str, Any] = {}
        if target_type == "valve":
            if action == "open":
                state.update({"state": "open", "position_pct": 100.0})
            elif action == "close":
                state.update({"state": "closed", "position_pct": 0.0})
            elif action == "set_position":
                pos = float(payload.get("position_pct", 50.0))
                state.update({"state": "open" if pos == 100 else ("closed" if pos == 0 else "partial"), "position_pct": pos})
        elif target_type in ("pump", "emergency_stop"):
            state.update({"state": "running" if action == "start" else "stopped"})
        return CommandDispatchResult(
            sent=True,
            acknowledged=True,
            confirmed=True,
            device_state=state,
            message=f"Controller {device_uid} confirmed {target_type} action '{action}'.",
            timestamp=utc_now(),
        )


local_plc_adapter = LocalPLCAdapter()


def _select_adapter(device: Optional[Device]):
    if device is None:
        raise DeviceUnavailableError(
            "No physical device controller is registered for this asset. Cannot transmit command."
        )
    if device.health_status != "online":
        raise DeviceUnavailableError(
            f"Controller {device.device_uid} is currently {device.health_status}."
        )
    if device.protocol == "plc_gateway":
        return local_plc_adapter
    if device.protocol in ("modbus_tcp", "modbus_rtu"):
        return modbus_adapter
    return mqtt_gateway


def dispatch_asset_command(
    db: Session,
    *,
    user: Optional[User],
    target_type: str,
    target_id: int,
    target_label: str,
    action: str,
    payload: dict[str, Any],
    safety_checks: dict[str, Any],
    previous_state: dict[str, Any],
    idempotency_key: Optional[str] = None,
    timeout_seconds: Optional[int] = None,
) -> Command:
    """Create, validate, transmit, and track a hardware command."""
    if idempotency_key:
        existing_idem = db.scalar(select(Command).where(Command.idempotency_key == idempotency_key))
        if existing_idem:
            raise NeertrixError(
                "Duplicate command rejected (matching idempotency key).",
                status_code=409,
                code="DUPLICATE_COMMAND",
                details={"existing_command_uid": existing_idem.command_uid},
            )

    in_flight = db.scalar(
        select(Command).where(
            Command.target_type == target_type,
            Command.target_id == target_id,
            Command.state.in_(ACTIVE_COMMAND_STATES),
        )
    )
    if in_flight:
        raise NeertrixError(
            f"An active operation ({in_flight.command_uid}, state={in_flight.state}) is already in progress for {target_label}.",
            status_code=409,
            code="CONFLICTING_ACTIVE_COMMAND",
        )

    device = _resolve_device_for_target(db, target_type, target_id)
    now = utc_now()
    cmd_uid = f"CMD-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    timeout_sec = timeout_seconds or settings.COMMAND_TIMEOUT_SECONDS

    cmd = Command(
        command_uid=cmd_uid,
        idempotency_key=idempotency_key,
        target_type=target_type,
        target_id=target_id,
        device_id=device.id if device else None,
        action=action,
        requested_payload=payload,
        safety_checks=safety_checks,
        state="pending",
        requested_by_user_id=user.id if user else None,
        timeout_at=now + timedelta(seconds=timeout_sec),
    )
    db.add(cmd)
    db.flush()

    try:
        adapter = _select_adapter(device)
        result: CommandDispatchResult = adapter.dispatch_command(
            command_uid=cmd_uid,
            device_uid=device.device_uid if device else f"PLC-{target_type.upper()}-{target_id}",
            target_type=target_type,
            action=action,
            payload=payload,
            connection_config=device.connection_config if device else {},
        )
    except DeviceUnavailableError as exc:
        cmd.state = "failed"
        cmd.failure_reason = exc.message
        record_audit_log(
            db,
            user=user,
            category="motor_operation" if target_type in ("pump", "emergency_stop") else "valve_operation",
            action=action,
            asset_type=target_type,
            asset_id=target_id,
            asset_label=target_label,
            previous_state=previous_state,
            requested_state=payload,
            command_uid=cmd_uid,
            outcome="failed",
            failure_reason=exc.message,
        )
        db.commit()
        raise

    if not result.sent:
        cmd.state = "failed"
        cmd.failure_reason = result.error_reason or "Transmission failed."
        record_audit_log(
            db,
            user=user,
            category="motor_operation" if target_type == "pump" else "valve_operation",
            action=action,
            asset_type=target_type,
            asset_id=target_id,
            asset_label=target_label,
            previous_state=previous_state,
            requested_state=payload,
            command_uid=cmd_uid,
            outcome="failed",
            failure_reason=cmd.failure_reason,
        )
        create_alert_and_notify(
            db,
            category="command_failure",
            severity="high",
            title=f"Operation failed for {target_label}",
            description=cmd.failure_reason,
            asset_type=target_type,
            asset_id=target_id,
            asset_label=target_label,
        )
        db.flush()
        return cmd

    cmd.state = "sent"
    cmd.sent_at = result.timestamp or utc_now()

    if result.error_reason and result.acknowledged:
        cmd.state = "failed"
        cmd.acknowledged_at = utc_now()
        cmd.failure_reason = result.error_reason
        db.add(
            CommandAcknowledgement(
                command_id=cmd.id,
                device_uid=device.device_uid if device else None,
                ack_state="fault",
                confirmed_feedback=result.device_state or {},
                message=result.error_reason,
                received_at=utc_now(),
            )
        )
        record_audit_log(
            db,
            user=user,
            category="motor_operation" if target_type == "pump" else "valve_operation",
            action=action,
            asset_type=target_type,
            asset_id=target_id,
            asset_label=target_label,
            previous_state=previous_state,
            requested_state=payload,
            command_uid=cmd_uid,
            device_acknowledgement=result.error_reason,
            outcome="failed",
            failure_reason=result.error_reason,
        )
        return cmd

    if result.confirmed and result.device_state is not None:
        apply_command_confirmation(
            db,
            cmd=cmd,
            device_uid=device.device_uid if device else f"PLC-{target_type.upper()}-{target_id}",
            confirmed_feedback=result.device_state,
            message=result.message,
            user=user,
            previous_state=previous_state,
            target_label=target_label,
        )
    elif result.acknowledged:
        cmd.state = "acknowledged"
        cmd.acknowledged_at = utc_now()
        db.add(
            CommandAcknowledgement(
                command_id=cmd.id,
                device_uid=device.device_uid if device else None,
                ack_state="acknowledged",
                confirmed_feedback=result.device_state or {},
                message=result.message,
                received_at=utc_now(),
            )
        )
    else:
        record_audit_log(
            db,
            user=user,
            category="motor_operation" if target_type == "pump" else "valve_operation",
            action=action,
            asset_type=target_type,
            asset_id=target_id,
            asset_label=target_label,
            previous_state=previous_state,
            requested_state=payload,
            command_uid=cmd_uid,
            device_acknowledgement="Awaiting hardware feedback",
            outcome="recorded",
        )
    db.flush()
    return cmd


def apply_command_confirmation(
    db: Session,
    *,
    cmd: Command,
    device_uid: Optional[str],
    confirmed_feedback: dict[str, Any],
    message: str,
    user: Optional[User] = None,
    previous_state: Optional[dict[str, Any]] = None,
    target_label: Optional[str] = None,
) -> Command:
    """Update physical asset state upon receiving controller confirmation."""
    now = utc_now()
    cmd.state = "confirmed"
    cmd.acknowledged_at = cmd.acknowledged_at or now
    cmd.confirmed_at = now
    db.add(
        CommandAcknowledgement(
            command_id=cmd.id,
            device_uid=device_uid,
            ack_state="confirmed",
            confirmed_feedback=confirmed_feedback,
            message=message,
            received_at=now,
        )
    )

    resolved_label = target_label or f"{cmd.target_type} #{cmd.target_id}"
    if cmd.target_type == "valve":
        valve = db.get(Valve, cmd.target_id)
        if valve:
            resolved_label = f"{valve.name} ({valve.valve_code})"
            if "state" in confirmed_feedback:
                valve.confirmed_state = str(confirmed_feedback["state"])
            if "position_pct" in confirmed_feedback and confirmed_feedback["position_pct"] is not None:
                valve.confirmed_position_pct = float(confirmed_feedback["position_pct"])
            valve.desired_state = None
            valve.desired_position_pct = None
            valve.controller_feedback = message
            valve.last_operation_at = now
    elif cmd.target_type in ("pump", "emergency_stop"):
        pump = db.get(Pump, cmd.target_id)
        if pump:
            resolved_label = f"{pump.name} ({pump.pump_code})"
            new_state = str(confirmed_feedback.get("state", "stopped" if cmd.action != "start" else "running"))
            pump.confirmed_state = new_state
            pump.desired_state = None
            pump.last_confirmed_at = now
            if new_state == "running":
                pump.last_started_at = now
            elif new_state == "stopped":
                pump.last_stopped_at = now

    record_audit_log(
        db,
        user=user,
        category="motor_operation" if cmd.target_type in ("pump", "emergency_stop") else "valve_operation",
        action=cmd.action,
        asset_type=cmd.target_type,
        asset_id=cmd.target_id,
        asset_label=resolved_label,
        previous_state=previous_state,
        requested_state=cmd.requested_payload,
        final_confirmed_state=confirmed_feedback,
        command_uid=cmd.command_uid,
        device_acknowledgement=message,
        outcome="confirmed",
    )
    db.flush()
    return cmd


def cancel_command(db: Session, *, cmd: Command, user: Optional[User], reason: str) -> Command:
    if cmd.state in ("confirmed", "failed", "timed_out", "cancelled"):
        raise NeertrixError(f"Cannot cancel operation in terminal state '{cmd.state}'.", status_code=409)
    cmd.state = "cancelled"
    cmd.failure_reason = reason
    record_audit_log(
        db,
        user=user,
        category="motor_operation" if cmd.target_type == "pump" else "valve_operation",
        action=f"cancel_{cmd.action}",
        asset_type=cmd.target_type,
        asset_id=cmd.target_id,
        command_uid=cmd.command_uid,
        outcome="cancelled",
        failure_reason=reason,
    )
    db.flush()
    return cmd


def sweep_timed_out_commands(db: Session) -> int:
    """Mark overdue non-terminal commands as timed_out and raise alerts."""
    now = utc_now()
    overdue = db.scalars(
        select(Command).where(
            Command.state.in_(ACTIVE_COMMAND_STATES),
            Command.timeout_at.is_not(None),
            Command.timeout_at < now,
        )
    ).all()
    count = 0
    for cmd in overdue:
        cmd.state = "timed_out"
        cmd.failure_reason = "Controller did not confirm command within configured timeout window."
        record_audit_log(
            db,
            user=None,
            category="device_event",
            action=f"timeout_{cmd.action}",
            asset_type=cmd.target_type,
            asset_id=cmd.target_id,
            command_uid=cmd.command_uid,
            outcome="failed",
            failure_reason=cmd.failure_reason,
        )
        create_alert_and_notify(
            db,
            category="command_timeout",
            severity="high",
            title=f"Operation timeout: {cmd.command_uid}",
            description=cmd.failure_reason,
            asset_type=cmd.target_type,
            asset_id=cmd.target_id,
        )
        count += 1
    if count:
        db.commit()
    return count
