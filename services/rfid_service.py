"""RFID walk-in parking sessions and payment-gated exits."""

import math
from datetime import datetime, timedelta

from flask import current_app, has_request_context, url_for
from sqlalchemy import update

from extensions import db
from models.entry_log import EntryLog
from models.exit_log import ExitLog
from models.gate_command import GateCommand
from models.parking_session import ParkingSession
from models.parking_slot import ParkingSlot
from services import offline_payment as payment_service


def _response(session=None, **values):
    vehicle = session.vehicle if session else None
    slot = session.slot if session else None
    result = {
        "success": True,
        "access_granted": False,
        "operation": "ENTRY",
        "code": "",
        "message": "",
        "session_id": session.id if session else None,
        "vehicle_number": vehicle.vehicle_number if vehicle else None,
        "slot_number": slot.slot_number if slot else None,
        "entry_method": "RFID" if session else None,
        "entry_time": (
            session.entry_time.isoformat()
            if session and session.entry_time else None
        ),
        "exit_time": (
            session.exit_time.isoformat()
            if session and session.exit_time else None
        ),
        "gate_command_id": None,
    }
    result.update(values)
    return result


def _fee_for(session, at):
    duration = at - session.entry_time
    minutes = max(0, math.ceil(duration.total_seconds() / 60))
    fee = payment_service.calculate_parking_fee(session.entry_time, at)
    return minutes, fee


def active_session(vehicle_id):
    return (
        ParkingSession.query
        .filter_by(vehicle_id=vehicle_id, status="ACTIVE")
        .order_by(ParkingSession.entry_time.desc())
        .first()
    )


def recently_completed_session(vehicle_id, cutoff):
    return (
        ParkingSession.query
        .filter(
            ParkingSession.vehicle_id == vehicle_id,
            ParkingSession.status == "COMPLETED",
            ParkingSession.exit_time.isnot(None),
            ParkingSession.exit_time >= cutoff,
        )
        .order_by(ParkingSession.exit_time.desc())
        .first()
    )


def start_walkin_session(vehicle, device_id):
    """Allocate a free slot and authorize a registered RFID vehicle."""
    existing = active_session(vehicle.id)
    if existing is not None:
        return _response(
            existing,
            code="ALREADY_INSIDE",
            message="Vehicle already has an active parking session",
        )

    try:
        slot = (
            ParkingSlot.query
            .filter_by(status="Available")
            .order_by(ParkingSlot.slot_number.asc())
            .with_for_update()
            .first()
        )

        if slot is None:
            return _response(
                code="NO_SLOT",
                message="No parking slot is currently available",
            )

        # Re-check after locking a slot so two simultaneous taps for the same
        # vehicle cannot create two walk-in sessions.
        existing = active_session(vehicle.id)
        if existing is not None:
            db.session.rollback()
            return _response(
                existing,
                code="ALREADY_INSIDE",
                message="Vehicle already has an active parking session",
            )

        now = datetime.now()
        parking_session = ParkingSession(
            vehicle_id=vehicle.id,
            slot_id=slot.id,
            entry_type="RFID",
            status="ACTIVE",
            payment_status="PENDING",
            entry_time=now,
            entry_device_id=device_id,
        )
        slot.status = "Occupied"
        db.session.add(parking_session)
        db.session.flush()

        db.session.add(EntryLog(
            session_id=parking_session.id,
            vehicle_number=vehicle.vehicle_number,
            slot_number=slot.slot_number,
            method="RFID",
            entry_time=now,
        ))

        gate_command = None
        if current_app.config.get("GATE_COMMAND_FOR_RFID", False):
            ttl = int(
                current_app.config.get("GATE_COMMAND_TTL_SECONDS", 120)
            )
            gate_command = GateCommand(
                device_id=device_id or current_app.config.get(
                    "IOT_DEFAULT_DEVICE_ID", "esp32-01"
                ),
                command="OPEN_GATE",
                session_id=parking_session.id,
                status="PENDING",
                message="Open entry gate for slot {}".format(
                    slot.slot_number
                ),
                expires_at=now + timedelta(seconds=ttl),
            )
            db.session.add(gate_command)

        db.session.commit()

        return _response(
            parking_session,
            access_granted=True,
            operation="ENTRY",
            code="RFID_ENTRY_GRANTED",
            message="RFID entry granted",
            gate_command_id=gate_command.id if gate_command else None,
        )

    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Could not start RFID walk-in session for vehicle %s",
            vehicle.id,
        )
        return _response(
            code="SERVICE_ERROR",
            message="Could not create the parking session",
            success=False,
        )


def request_walkin_exit(parking_session, device_id):
    """Calculate the fee but keep the exit gate closed until payment."""
    if parking_session.status == "PAYMENT_PENDING":
        fee = float(parking_session.parking_fee or 0)
        return _payment_required_response(parking_session, fee)

    if parking_session.status != "ACTIVE":
        return _response(
            parking_session,
            operation="EXIT",
            code="SESSION_CLOSED",
            message="Parking session is already closed",
        )

    now = datetime.now()
    duration_minutes, fee = _fee_for(parking_session, now)
    parking_session.status = "PAYMENT_PENDING"
    parking_session.exit_requested_at = now
    parking_session.duration_minutes = duration_minutes
    parking_session.parking_fee = fee
    parking_session.exit_device_id = device_id

    try:
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Could not prepare RFID exit for session %s",
            parking_session.id,
        )
        return _response(
            parking_session,
            operation="EXIT",
            code="SERVICE_ERROR",
            message="Could not calculate the exit amount",
            success=False,
        )

    return _payment_required_response(parking_session, fee)


def _payment_required_response(parking_session, fee):
    if has_request_context():
        payment_url = url_for(
            "rfid.exit_payment",
            session_id=parking_session.id,
            _external=True,
        )
    else:
        payment_url = "/rfid/session/{}/pay".format(parking_session.id)
    return _response(
        parking_session,
        operation="EXIT",
        code="PAYMENT_REQUIRED",
        message="Payment required before the exit gate can open",
        access_granted=False,
        payment_required=True,
        parking_fee=float(fee),
        duration_minutes=parking_session.duration_minutes,
        exit_time=(
            parking_session.exit_requested_at.isoformat()
            if parking_session.exit_requested_at else None
        ),
        payment_url=payment_url,
    )


def pay_and_complete_exit(parking_session, user_id):
    """Deduct the owner's wallet and queue the exit gate command."""
    if not parking_session.vehicle or parking_session.vehicle.user_id != user_id:
        return {
            "success": False,
            "message": "Access denied",
        }

    if parking_session.status == "COMPLETED":
        return {
            "success": False,
            "message": "Parking session is already completed",
        }

    if parking_session.status != "PAYMENT_PENDING":
        return {
            "success": False,
            "message": "Request the RFID exit amount first",
        }

    fee = float(parking_session.parking_fee or 0)
    if fee <= 0:
        return {
            "success": False,
            "message": "Invalid parking fee",
        }

    try:
        transaction = payment_service.record_offline_payment(
            user_id=user_id,
            vehicle_number=parking_session.vehicle.vehicle_number,
            parking_id=parking_session.id,
            amount=fee,
        )
    except ValueError as exc:
        return {
            "success": False,
            "message": str(exc),
        }

    now = datetime.now()
    slot = parking_session.slot

    try:
        parking_session.status = "COMPLETED"
        parking_session.payment_status = "PAID"
        parking_session.payment_transaction_id = transaction.transaction_id
        parking_session.exit_time = now

        if slot is not None:
            slot.status = "Available"

        db.session.add(ExitLog(
            session_id=parking_session.id,
            vehicle_number=parking_session.vehicle.vehicle_number,
            slot_number=slot.slot_number if slot else None,
            method="RFID",
            exit_time=now,
            parking_fee=fee,
            duration_minutes=parking_session.duration_minutes,
        ))

        ttl = int(current_app.config.get("GATE_COMMAND_TTL_SECONDS", 120))
        gate_command = GateCommand(
            device_id=parking_session.exit_device_id or current_app.config.get(
                "IOT_DEFAULT_DEVICE_ID", "esp32-01"
            ),
            command="OPEN_GATE",
            session_id=parking_session.id,
            status="PENDING",
            message="Open exit gate for slot {}".format(
                slot.slot_number if slot else ""
            ),
            expires_at=now + timedelta(seconds=ttl),
        )
        db.session.add(gate_command)
        db.session.commit()

        return {
            "success": True,
            "message": "Payment successful. Exit gate command queued.",
            "transaction_id": transaction.transaction_id,
            "gate_command_id": gate_command.id,
        }

    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Could not complete paid RFID exit for session %s",
            parking_session.id,
        )
        return {
            "success": False,
            "message": "Payment was recorded but the exit could not be completed. Contact an administrator.",
        }
