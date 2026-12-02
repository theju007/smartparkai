
from datetime import datetime
from functools import wraps

from flask import Blueprint, jsonify, request, current_app

from extensions import db
from models.parking_slot import ParkingSlot
from models.booking import Booking
from models.gate_command import GateCommand
from models.parking_session import ParkingSession
from services import entry_service


api = Blueprint("api", __name__, url_prefix="/api/iot")


# =====================================================
# DEVICE AUTHENTICATION
# =====================================================

def device_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):

        expected_key = current_app.config.get("IOT_DEVICE_API_KEY")
        supplied_key = request.headers.get("X-Device-Key")

        if not expected_key or supplied_key != expected_key:
            return jsonify({
                "success": False,
                "message": "Device authentication failed"
            }), 401

        return function(*args, **kwargs)

    return wrapper


# =====================================================
# HEALTH CHECK
# =====================================================

@api.route("/health", methods=["GET"])
@device_required
def health():

    return jsonify({
        "success": True,
        "message": "SmartPark AI IoT API connected",
        "server_time": datetime.utcnow().isoformat()
    }), 200


# =====================================================
# RECEIVE PARKING SENSOR DATA
# =====================================================

@api.route("/sensors", methods=["POST"])
@device_required
def receive_sensors():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON data"
        }), 400

    slots = data.get("slots")

    if not isinstance(slots, dict):
        return jsonify({
            "success": False,
            "message": "Missing slots object"
        }), 400

    # ESP32 sensor names mapped to existing MySQL slots
    slot_mapping = {
        "P1": "001",
        "P2": "002",
        "P3": "003",
        "P4": "004"
    }

    required_slots = list(slot_mapping.keys())

    # Validate incoming slot names
    if set(slots.keys()) != set(required_slots):
        return jsonify({
            "success": False,
            "message": "Expected P1, P2, P3 and P4"
        }), 400

    # Validate sensor values
    if any(type(slots[name]) is not bool for name in required_slots):
        return jsonify({
            "success": False,
            "message": "Slot values must be true or false"
        }), 400

    now = datetime.utcnow()

    try:

        parking_records = {}

        # ---------------------------------------------
        # FIND ALL FOUR DATABASE SLOTS
        # ---------------------------------------------

        for sensor_name, database_slot in slot_mapping.items():

            parking_slot = ParkingSlot.query.filter_by(
                slot_number=database_slot
            ).first()

            if parking_slot is None:

                db.session.rollback()

                return jsonify({
                    "success": False,
                    "message": f"Database slot {database_slot} not found"
                }), 404

            parking_records[sensor_name] = parking_slot

        updated_slots = []

        # ---------------------------------------------
        # UPDATE PARKING SLOT STATUS
        # ---------------------------------------------

        for sensor_name in required_slots:

            parking_slot = parking_records[sensor_name]

            is_occupied = slots[sensor_name]

            # Find a paid booking that has not expired.
            # This also preserves future paid reservations.
            paid_booking = Booking.query.filter(
                Booking.slot_id == parking_slot.id,
                Booking.status == "Booked",
                Booking.payment_status == "Paid",
                Booking.exit_time > now
            ).first()

            active_booking = Booking.query.filter(
                Booking.slot_id == parking_slot.id,
                Booking.status == "Booked",
                Booking.entry_recorded_at.isnot(None),
                Booking.exit_recorded_at.is_(None),
            ).first()

            active_session = ParkingSession.query.filter(
                ParkingSession.slot_id == parking_slot.id,
                ParkingSession.status.in_(["ACTIVE", "PAYMENT_PENDING"]),
            ).first()

            # Physical sensor has priority
            if is_occupied:

                parking_slot.status = "Occupied"

            # Preserve paid reservations
            elif active_booking or active_session:
                parking_slot.status = "Occupied"

            elif paid_booking:

                parking_slot.status = "Reserved"

            # No physical vehicle and no unexpired paid booking
            else:

                parking_slot.status = "Available"

            updated_slots.append({
                "sensor": sensor_name,
                "database_slot": parking_slot.slot_number,
                "sensor_occupied": is_occupied,
                "database_status": parking_slot.status
            })

        # ---------------------------------------------
        # SAVE DATABASE CHANGES
        # ---------------------------------------------

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Parking sensor data synchronized",
            "updated_slots": updated_slots,
            "received_at": now.isoformat()
        }), 200

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "IoT parking sensor synchronization failed"
        )

        return jsonify({
            "success": False,
            "message": "Database synchronization failed"
        }), 500


# =====================================================
# RFID VEHICLE AUTHORIZATION
# =====================================================

@api.route("/rfid/authorize", methods=["POST"])
@device_required
def authorize_rfid():

    data = request.get_json(silent=True)

    # Validate request
    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "access_granted": False,
            "message": "Invalid JSON request"
        }), 400

    rfid_uid = data.get("uid")

    if not isinstance(rfid_uid, str) or not rfid_uid.strip():
        return jsonify({
            "success": False,
            "access_granted": False,
            "message": "RFID UID is required"
        }), 400

    device_id = data.get("device_id") or "esp32-01"

    try:
        result = entry_service.authorize_rfid(
            rfid_uid,
            device_id=device_id,
        )
    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception("RFID authorization failed")
        return jsonify({
            "success": False,
            "access_granted": False,
            "message": "Authorization service error"
        }), 500

    # Preserve the old firmware response keys while adding the new
    # entry/gate metadata.
    result.setdefault("vehicle_number", None)
    result.setdefault("booking_id", None)
    result.setdefault("slot_number", None)

    return jsonify(result), (200 if result.get("success") else 500)


# =====================================================
# ESP32 GATE COMMAND QUEUE
# =====================================================

@api.route("/gate/command", methods=["GET"])
@device_required
def gate_command():

    now = datetime.now()
    device_id = request.args.get("device_id") or "esp32-01"

    try:
        # Expire commands that were never delivered/acknowledged.
        GateCommand.query.filter(
            GateCommand.status.in_(["PENDING", "SENT"]),
            GateCommand.expires_at.isnot(None),
            GateCommand.expires_at <= now,
        ).update(
            {"status": "EXPIRED"},
            synchronize_session=False,
        )

        command = (
            GateCommand.query
            .filter_by(device_id=device_id, status="PENDING")
            .filter(
                (GateCommand.expires_at.is_(None))
                | (GateCommand.expires_at > now)
            )
            .order_by(GateCommand.created_at.asc())
            .first()
        )

        if command is None:
            db.session.commit()
            return jsonify({
                "success": True,
                "command": None,
            }), 200

        command.status = "SENT"
        command.delivered_at = now
        db.session.commit()

        slot_number = (
            command.booking.slot.slot_number
            if command.booking and command.booking.slot else None
        )
        if slot_number is None and command.parking_session:
            slot_number = (
                command.parking_session.slot.slot_number
                if command.parking_session.slot else None
            )

        return jsonify({
            "success": True,
            "command": {
                "id": command.id,
                "command": command.command,
                "booking_id": command.booking_id,
                "session_id": command.session_id,
                "slot_number": slot_number,
                "message": command.message,
                "expires_at": (
                    command.expires_at.isoformat()
                    if command.expires_at else None
                ),
            },
        }), 200

    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception("Gate command polling failed")
        return jsonify({
            "success": False,
            "message": "Gate command service error",
        }), 500


@api.route("/gate/ack", methods=["POST"])
@device_required
def gate_ack():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request",
        }), 400

    command_id = data.get("command_id")
    status = str(data.get("status", "ACKED")).upper()

    if status not in ("ACKED", "FAILED"):
        return jsonify({
            "success": False,
            "message": "status must be ACKED or FAILED",
        }), 400

    command = db.session.get(GateCommand, command_id)

    if command is None:
        return jsonify({
            "success": False,
            "message": "Gate command not found",
        }), 404

    command.status = status
    command.acked_at = datetime.now()
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Gate command acknowledged",
        "command_id": command.id,
        "status": command.status,
    }), 200
