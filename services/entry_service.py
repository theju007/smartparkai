"""Common entry authorization for QR and RFID.

Both entry methods must apply the same rules and must never allow the same
booking to be used twice. The booking row is claimed with a conditional
UPDATE so two simultaneous scans cannot both succeed.
"""

from datetime import datetime, timedelta
from urllib.parse import parse_qs, unquote, urlparse

from flask import current_app
from sqlalchemy import func, update

from extensions import db
from models.booking import Booking
from models.entry_log import EntryLog
from models.gate_command import GateCommand
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from services import exit_service
from services import rfid_service
from services.qr_service import hash_token


def normalize_qr_token(value):
    """Return a bare token from either a raw token or a scanned QR URL."""
    if not isinstance(value, str):
        return None

    text = value.strip()

    if not text or len(text) > 2048:
        return None

    parsed = urlparse(text)

    if parsed.query:
        token = parse_qs(parsed.query).get("token", [""])[0]
        if token:
            text = token

    text = unquote(text).strip()

    if not text or len(text) > 512:
        return None

    return text


def _failure(code, message, booking=None, vehicle_number=None,
             success=True):
    return {
        "success": success,
        "access_granted": False,
        "code": code,
        "message": message,
        "booking_id": booking.id if booking else None,
        "vehicle_number": (
            booking.vehicle.vehicle_number
            if booking and booking.vehicle else vehicle_number
        ),
        "slot_number": (
            booking.slot.slot_number
            if booking and booking.slot else None
        ),
        "entry_method": None,
        "gate_command_id": None,
    }


def _validate_booking(booking, now, user_id=None, is_admin=False):
    if booking is None:
        return _failure("INVALID_BOOKING", "Access Denied")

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

    if booking.status == "Cancelled":
        return _failure("CANCELLED", "Booking Cancelled", booking)

    if booking.status != "Booked":
        return _failure(
            "INVALID_BOOKING",
            "Booking is no longer active",
            booking,
        )

    if booking.payment_status != "Paid":
        return _failure(
            "PAYMENT_PENDING",
            "Payment Not Completed",
            booking,
        )

    if booking.entry_recorded_at is not None:
        return _failure(
            "ALREADY_USED",
            "Entry Already Recorded",
            booking,
        )

    early_minutes = int(
        current_app.config.get("QR_ENTRY_EARLY_MINUTES", 30)
    )
    earliest_entry = booking.entry_time - timedelta(minutes=early_minutes)

    if now < earliest_entry:
        return _failure(
            "NOT_YET_VALID",
            "Booking Not Yet Valid",
            booking,
        )

    if now > booking.exit_time:
        return _failure("EXPIRED", "Booking Expired", booking)

    slot = booking.slot or ParkingSlot.query.get(booking.slot_id)

    if slot is None:
        return _failure(
            "SLOT_MISSING",
            "Booking parking slot not found",
            booking,
            success=False,
        )

    if slot.status == "Occupied":
        return _failure(
            "SLOT_OCCUPIED",
            "Slot Already Occupied",
            booking,
        )

    return None


def _claim_and_grant(booking, method, now, device_id,
                     create_gate_command):
    booking_id = booking.id
    vehicle_number = (
        booking.vehicle.vehicle_number if booking.vehicle else None
    )
    slot = booking.slot or ParkingSlot.query.get(booking.slot_id)
    slot_number = slot.slot_number if slot else None

    claim = db.session.execute(
        update(Booking)
        .where(
            Booking.id == booking_id,
            Booking.entry_recorded_at.is_(None),
        )
        .values(
            entry_recorded_at=now,
            entry_method=method,
        )
    )

    if claim.rowcount != 1:
        db.session.rollback()
        return _failure(
            "ALREADY_USED",
            "Entry Already Recorded",
            booking,
        )

    try:
        booking.entry_recorded_at = now
        booking.entry_method = method

        if slot is not None:
            slot.status = "Occupied"

        db.session.add(EntryLog(
            booking_id=booking_id,
            vehicle_number=vehicle_number,
            slot_number=slot_number,
            method=method,
            entry_time=now,
        ))

        gate_command = None

        if create_gate_command:
            ttl = int(
                current_app.config.get("GATE_COMMAND_TTL_SECONDS", 30)
            )
            gate_command = GateCommand(
                device_id=device_id or "esp32-01",
                command="OPEN_GATE",
                booking_id=booking_id,
                status="PENDING",
                message="Open gate for slot {}".format(slot_number or ""),
                expires_at=now + timedelta(seconds=ttl),
            )
            db.session.add(gate_command)

        db.session.flush()

        gate_command_id = gate_command.id if gate_command else None

        db.session.commit()

        return {
            "success": True,
            "access_granted": True,
            "operation": "ENTRY",
            "code": "GRANTED",
            "message": "Access Granted",
            "booking_id": booking_id,
            "vehicle_number": vehicle_number,
            "slot_number": slot_number,
            "entry_method": method,
            "gate_command_id": gate_command_id,
        }

    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Entry authorization failed for booking %s", booking_id
        )
        return _failure(
            "SERVICE_ERROR",
            "Authorization service error",
            success=False,
        )


def _authorize_booking(booking, method, now, user_id=None,
                       is_admin=False, device_id=None,
                       create_gate_command=True):
    error = _validate_booking(
        booking,
        now,
        user_id=user_id,
        is_admin=is_admin,
    )
    if error is not None:
        return error

    return _claim_and_grant(
        booking,
        method,
        now,
        device_id,
        create_gate_command=create_gate_command,
    )


def authorize_qr(raw_token, user_id, is_admin=False,
                 device_id="esp32-01"):
    token = normalize_qr_token(raw_token)

    if not token:
        return _failure(
            "INVALID_TOKEN",
            "Invalid QR: Access Denied",
            success=False,
        )

    token_hash = hash_token(token)
    booking = Booking.query.filter_by(
        qr_token_hash=token_hash
    ).first()

    if booking is None:
        current_app.logger.info(
            "QR verification failed: no booking for token hash %s",
            token_hash[:12],
        )
        return _failure(
            "INVALID_QR",
            "Invalid or outdated QR: Access Denied",
        )

    if booking.entry_recorded_at is not None:
        return exit_service.complete_booking_exit(
            booking,
            "QR",
            device_id=device_id,
            user_id=user_id,
            is_admin=is_admin,
            create_gate_command=True,
        )

    return _authorize_booking(
        booking,
        "QR",
        datetime.now(),
        user_id=user_id,
        is_admin=is_admin,
        device_id=device_id,
        create_gate_command=True,
    )


def queue_gate_open(booking_id, device_id=None):
    """Queue another OPEN_GATE command for an entry that was just granted.

    This lets the phone retry when the ESP32 was offline or the original
    command expired before the device polled for it.
    """
    booking = db.session.get(Booking, booking_id)

    if booking is None:
        return _failure(
            "INVALID_BOOKING",
            "Booking not found",
            success=False,
        )

    if booking.entry_recorded_at is None:
        return _failure(
            "ENTRY_NOT_RECORDED",
            "Entry has not been recorded yet",
            booking,
        )

    now = datetime.now()
    retry_window = int(
        current_app.config.get("GATE_RETRY_WINDOW_SECONDS", 900)
    )

    retry_reference = (
        booking.exit_recorded_at or booking.entry_recorded_at
    )

    if retry_reference < now - timedelta(seconds=retry_window):
        return _failure(
            "RETRY_WINDOW_EXPIRED",
            "The gate retry window has expired",
            booking,
        )

    device_id = device_id or current_app.config.get(
        "IOT_DEFAULT_DEVICE_ID", "esp32-01"
    )

    existing = (
        GateCommand.query
        .filter(
            GateCommand.booking_id == booking_id,
            GateCommand.device_id == device_id,
            GateCommand.command == "OPEN_GATE",
            GateCommand.status.in_(["PENDING", "SENT"]),
        )
        .filter(
            (GateCommand.expires_at.is_(None))
            | (GateCommand.expires_at > now)
        )
        .order_by(GateCommand.id.desc())
        .first()
    )

    if existing is not None:
        return {
            "success": True,
            "access_granted": True,
            "code": "GATE_ALREADY_QUEUED",
            "message": "Gate command is already queued",
            "booking_id": booking.id,
            "vehicle_number": (
                booking.vehicle.vehicle_number if booking.vehicle else None
            ),
            "slot_number": (
                booking.slot.slot_number if booking.slot else None
            ),
            "entry_method": booking.entry_method,
            "operation": "EXIT" if booking.exit_recorded_at else "ENTRY",
            "gate_command_id": existing.id,
            "gate_status": existing.status,
        }

    slot = booking.slot or ParkingSlot.query.get(booking.slot_id)
    slot_number = slot.slot_number if slot else None
    ttl = int(current_app.config.get("GATE_COMMAND_TTL_SECONDS", 120))

    gate_command = GateCommand(
        device_id=device_id,
        command="OPEN_GATE",
        booking_id=booking.id,
        status="PENDING",
        message="Re-open {} gate for slot {}".format(
            "exit" if booking.exit_recorded_at else "entry",
            slot_number or "",
        ),
        expires_at=now + timedelta(seconds=ttl),
    )

    try:
        db.session.add(gate_command)
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Could not queue gate command for booking %s", booking_id
        )
        return _failure(
            "SERVICE_ERROR",
            "Could not send the gate command",
            booking,
            success=False,
        )

    return {
        "success": True,
        "access_granted": True,
        "code": "GATE_QUEUED",
        "message": "Gate opening command sent",
        "booking_id": booking.id,
        "vehicle_number": (
            booking.vehicle.vehicle_number if booking.vehicle else None
        ),
        "slot_number": slot_number,
        "entry_method": booking.entry_method,
        "operation": "EXIT" if booking.exit_recorded_at else "ENTRY",
        "gate_command_id": gate_command.id,
        "gate_status": gate_command.status,
    }


def authorize_rfid(rfid_uid, device_id="esp32-01"):
    if not isinstance(rfid_uid, str) or not rfid_uid.strip():
        return _failure(
            "INVALID_UID",
            "RFID UID is required",
            success=False,
        )

    normalized_uid = " ".join(
        rfid_uid.strip().upper().split()
    )

    vehicle = Vehicle.query.filter(
        func.upper(func.trim(Vehicle.rfid_uid)) == normalized_uid
    ).first()

    if vehicle is None:
        return _failure(
            "RFID_NOT_REGISTERED",
            "RFID card is not registered",
        )

    if (vehicle.rfid_status or "ACTIVE").upper() != "ACTIVE":
        return _failure(
            "RFID_BLOCKED",
            "RFID card is blocked",
            vehicle_number=vehicle.vehicle_number,
        )

    now = datetime.now()

    walkin_session = rfid_service.active_session(vehicle.id)
    if walkin_session is not None:
        return rfid_service.request_walkin_exit(
            walkin_session,
            device_id,
        )

    active_booking = (
        Booking.query
        .filter(
            Booking.vehicle_id == vehicle.id,
            Booking.status == "Booked",
            Booking.entry_recorded_at.isnot(None),
            Booking.exit_recorded_at.is_(None),
        )
        .order_by(Booking.entry_recorded_at.desc())
        .first()
    )

    if active_booking is not None:
        return exit_service.complete_booking_exit(
            active_booking,
            "RFID",
            device_id=device_id,
            create_gate_command=bool(
                current_app.config.get("GATE_COMMAND_FOR_RFID", False)
            ),
        )

    candidates = (
        Booking.query
        .filter(
            Booking.vehicle_id == vehicle.id,
            Booking.status == "Booked",
            Booking.payment_status == "Paid",
            Booking.exit_time > now,
        )
        .order_by(Booking.entry_time.asc())
        .all()
    )

    if not candidates:
        cooldown = int(
            current_app.config.get("RFID_REENTRY_COOLDOWN_SECONDS", 30)
        )
        recent_cutoff = now - timedelta(seconds=cooldown)
        recently_exited = (
            Booking.query
            .filter(
                Booking.vehicle_id == vehicle.id,
                Booking.status == "Completed",
                Booking.exit_recorded_at.isnot(None),
                Booking.exit_recorded_at >= recent_cutoff,
            )
            .first()
        )
        if recently_exited is None:
            recently_exited = rfid_service.recently_completed_session(
                vehicle.id,
                recent_cutoff,
            )

        if recently_exited is not None:
            return _failure(
                "EXIT_ALREADY_COMPLETED",
                "Exit was just completed. Please wait before scanning again.",
                vehicle_number=vehicle.vehicle_number,
            )

        return rfid_service.start_walkin_session(vehicle, device_id)

    first_error = None

    for booking in candidates:
        error = _validate_booking(booking, now)
        if error is None:
            return _claim_and_grant(
                booking,
                "RFID",
                now,
                device_id,
                create_gate_command=bool(
                    current_app.config.get("GATE_COMMAND_FOR_RFID", False)
                ),
            )
        if first_error is None:
            first_error = error

    return first_error
