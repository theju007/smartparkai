"""Shared QR, RFID and manual vehicle-exit processing."""

import math
import os
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import update

from extensions import db
from models.booking import Booking
from models.exit_log import ExitLog
from models.gate_command import GateCommand
from models.parking_slot import ParkingSlot


def _failure(code, message, booking=None, success=True):
    return {
        "success": success,
        "access_granted": False,
        "operation": "EXIT",
        "code": code,
        "message": message,
        "booking_id": booking.id if booking else None,
        "vehicle_number": (
            booking.vehicle.vehicle_number
            if booking and booking.vehicle else None
        ),
        "slot_number": (
            booking.slot.slot_number
            if booking and booking.slot else None
        ),
        "entry_method": booking.entry_method if booking else None,
        "exit_method": booking.exit_method if booking else None,
        "gate_command_id": None,
    }


def _remove_qr_files(booking):
    if not booking.qr_filename:
        return

    folder = current_app.config.get("QR_CODE_FOLDER") or os.path.join(
        current_app.root_path,
        "static",
        "qr_codes",
    )
    path = os.path.join(folder, booking.qr_filename)

    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        current_app.logger.warning(
            "Could not remove QR file %s", path, exc_info=True
        )

    booking.qr_filename = None
    booking.qr_token_hash = None
    booking.qr_token_created_at = None


def complete_booking_exit(booking, method, device_id=None,
                          user_id=None, is_admin=False,
                          create_gate_command=True):
    """Complete one active booking and authorize the exit gate.

    The conditional update makes repeated QR/RFID scans idempotent. Only the
    first scan that claims ``exit_recorded_at`` can open the exit gate.
    """
    if booking is None:
        return _failure("INVALID_BOOKING", "Booking not found", success=False)

    if (
        user_id is not None
        and not is_admin
        and booking.user_id != user_id
    ):
        return _failure(
            "ACCESS_DENIED",
            "Access Denied: this pass belongs to another user",
            booking,
        )

    if booking.entry_recorded_at is None:
        return _failure(
            "ENTRY_NOT_RECORDED",
            "Vehicle has not entered yet",
            booking,
        )

    if booking.exit_recorded_at is not None or booking.status == "Completed":
        return _failure(
            "ALREADY_EXITED",
            "Vehicle exit was already recorded",
            booking,
        )

    if booking.status != "Booked":
        return _failure(
            "INVALID_BOOKING",
            "Booking is no longer active",
            booking,
        )

    now = datetime.now()
    entry_time = booking.entry_recorded_at

    if now < entry_time:
        return _failure(
            "INVALID_EXIT_TIME",
            "Vehicle cannot exit before entry",
            booking,
        )

    duration = now - entry_time
    duration_minutes = max(0, math.ceil(duration.total_seconds() / 60))
    hours = max(1, math.ceil(duration.total_seconds() / 3600))
    rate_per_hour = int(current_app.config.get("PARKING_RATE_PER_HOUR", 100))
    minimum_fee = int(current_app.config.get("MINIMUM_PARKING_FEE", 100))
    parking_fee = max(minimum_fee, hours * rate_per_hour)

    claim = db.session.execute(
        update(Booking)
        .where(
            Booking.id == booking.id,
            Booking.entry_recorded_at.isnot(None),
            Booking.exit_recorded_at.is_(None),
            Booking.status == "Booked",
        )
        .values(
            status="Completed",
            exit_time=now,
            exit_recorded_at=now,
            exit_method=method,
            parking_fee=parking_fee,
        )
    )

    if claim.rowcount != 1:
        db.session.rollback()
        db.session.refresh(booking)
        return _failure(
            "ALREADY_EXITED",
            "Vehicle exit was already recorded",
            booking,
        )

    try:
        slot = booking.slot or db.session.get(
            ParkingSlot, booking.slot_id
        )
        if slot is not None:
            slot.status = "Available"

        db.session.add(ExitLog(
            booking_id=booking.id,
            vehicle_number=(
                booking.vehicle.vehicle_number if booking.vehicle else None
            ),
            slot_number=slot.slot_number if slot else None,
            method=method,
            exit_time=now,
            parking_fee=parking_fee,
            duration_minutes=duration_minutes,
        ))

        gate_command = None
        if create_gate_command:
            ttl = int(
                current_app.config.get("GATE_COMMAND_TTL_SECONDS", 120)
            )
            gate_command = GateCommand(
                device_id=device_id or current_app.config.get(
                    "IOT_DEFAULT_DEVICE_ID", "esp32-01"
                ),
                command="OPEN_GATE",
                booking_id=booking.id,
                status="PENDING",
                message="Open exit gate for slot {}".format(
                    slot.slot_number if slot else ""
                ),
                expires_at=now + timedelta(seconds=ttl),
            )
            db.session.add(gate_command)

        _remove_qr_files(booking)
        db.session.flush()
        gate_command_id = gate_command.id if gate_command else None
        db.session.commit()

        return {
            "success": True,
            "access_granted": True,
            "operation": "EXIT",
            "code": "EXIT_GRANTED",
            "message": "Exit Granted",
            "booking_id": booking.id,
            "vehicle_number": (
                booking.vehicle.vehicle_number if booking.vehicle else None
            ),
            "slot_number": slot.slot_number if slot else None,
            "entry_method": booking.entry_method,
            "exit_method": method,
            "duration_minutes": duration_minutes,
            "parking_fee": float(parking_fee),
            "gate_command_id": gate_command_id,
        }

    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Vehicle exit failed for booking %s", booking.id
        )
        return _failure(
            "SERVICE_ERROR",
            "Exit service error",
            booking,
            success=False,
        )
