"""Data-access helpers for the SmartPark AI Assistant.

Every function here reads real data from the models/MySQL database.
The chatbot never guesses parking information; it only uses the
values returned by these functions.
"""

import re
from datetime import datetime

from models.parking_slot import ParkingSlot
from models.booking import Booking
from models.vehicle import Vehicle

# Parking pricing mirrors the live booking logic in routes/booking.py
# (rate_per_hour = 100, minimum charge = 100).
RATE_PER_HOUR = 100
MIN_PARKING_FEE = 100


def get_slot_counts():
    """Return the number of slots in each status."""
    total = ParkingSlot.query.count()
    counts = {"Available": 0, "Reserved": 0, "Occupied": 0}
    for row in (
        ParkingSlot.query
        .with_entities(ParkingSlot.status)
        .all()
    ):
        status = row[0]
        if status in counts:
            counts[status] += 1
    counts["total"] = total
    return counts


def get_available_slots():
    """Return all currently available parking slots."""
    rows = ParkingSlot.query.filter_by(status="Available").all()
    return [_slot_dict(slot) for slot in rows]


def get_slot_status(slot_ref):
    """Return the status of a single slot.

    Matches by exact slot number (case-insensitive) or by id.
    Returns None when the slot does not exist.
    """
    if not slot_ref:
        return None

    slot = None

    if str(slot_ref).isdigit():
        slot = ParkingSlot.query.filter(
            ParkingSlot.slot_number == str(slot_ref)
        ).first()
        if slot is None:
            slot = ParkingSlot.query.get(int(slot_ref))

    if slot is None:
        slot = ParkingSlot.query.filter(
            ParkingSlot.slot_number.ilike(str(slot_ref).strip())
        ).first()

    return _slot_dict(slot) if slot else None


def find_slot_in_message(message):
    """Try to find an existing slot referenced in a message.

    Only returns a slot that actually exists in the database, so the
    chatbot can never hallucinate slot numbers.
    """
    if not message:
        return None

    slots = ParkingSlot.query.all()

    text = message.lower()

    for slot in slots:
        number = slot.slot_number.lower()
        if number in text.split():
            return slot

    for slot in slots:
        number = slot.slot_number.lower()
        if number in text:
            return slot

    match = re.search(r"(?:slot\s+)?([A-Za-z]{1,3}\d{1,4})\b", message)
    if match:
        ref = match.group(1)
        for slot in slots:
            if slot.slot_number.lower() == ref.lower():
                return slot

    return None


def _slot_dict(slot):
    return {
        "slot_number": slot.slot_number,
        "floor": slot.floor,
        "slot_type": slot.slot_type,
        "status": slot.status,
    }


def calculate_parking_price(hours):
    """Calculate parking price using the real SmartPark AI rate.

    Mirrors routes/booking.py: ₹100/hour with a ₹100 minimum.
    """
    try:
        hours = float(hours)
    except (TypeError, ValueError):
        return None

    if hours <= 0:
        hours = 0

    amount = max(MIN_PARKING_FEE, round(hours * RATE_PER_HOUR))
    return {
        "hours": hours,
        "rate_per_hour": RATE_PER_HOUR,
        "minimum_fee": MIN_PARKING_FEE,
        "amount": amount,
        "currency": "INR",
    }


def get_user_bookings(user_id, limit=5):
    """Return the most recent bookings of a user."""
    rows = (
        Booking.query
        .filter_by(user_id=user_id)
        .order_by(Booking.id.desc())
        .limit(limit)
        .all()
    )
    return [_booking_dict(b) for b in rows]


def get_booking_status(booking_id, user_id=None):
    """Return a single booking's details.

    When user_id is given, only that user's booking is returned.
    """
    booking = Booking.query.get(booking_id)
    if booking is None:
        return None
    if user_id is not None and booking.user_id != user_id:
        return None
    return _booking_dict(booking)


def get_vehicles(user_id):
    """Return the registered vehicles of a user."""
    rows = Vehicle.query.filter_by(user_id=user_id).all()
    return [_vehicle_dict(v) for v in rows]


def get_slots_free_in_window(entry_time, exit_time, days):
    """Return available slots with no overlapping active booking.

    A slot is only suggested when it is currently Available and has no
    existing non-cancelled booking that overlaps the requested window.
    """
    available = ParkingSlot.query.filter_by(status="Available").all()
    result = []

    for slot in available:
        overlaps = Booking.query.filter(
            Booking.slot_id == slot.id,
            Booking.status.in_(["Booked", "Completed"]),
            Booking.entry_time < exit_time,
            Booking.exit_time > entry_time,
            Booking.booking_date >= days,
        ).first()
        if overlaps is None:
            result.append(_slot_dict(slot))

    return result


def _booking_dict(booking):
    return {
        "id": booking.id,
        "slot_number": booking.slot.slot_number if booking.slot else None,
        "slot_status": booking.slot.status if booking.slot else None,
        "vehicle_number": (
            booking.vehicle.vehicle_number if booking.vehicle else None
        ),
        "vehicle_type": (
            booking.vehicle.vehicle_type if booking.vehicle else None
        ),
        "booking_date": (
            booking.booking_date.isoformat()
            if booking.booking_date else None
        ),
        "entry_time": (
            booking.entry_time.strftime("%Y-%m-%d %H:%M")
            if booking.entry_time else None
        ),
        "exit_time": (
            booking.exit_time.strftime("%Y-%m-%d %H:%M")
            if booking.exit_time else None
        ),
        "status": booking.status,
        "parking_fee": (
            float(booking.parking_fee)
            if booking.parking_fee is not None else 0
        ),
        "payment_status": booking.payment_status,
        "payment_method": booking.payment_method,
        "qr_available": bool(booking.qr_filename),
        "qr_path": (
            "/static/qr_codes/" + booking.qr_filename
            if booking.qr_filename else None
        ),
    }


def _vehicle_dict(vehicle):
    return {
        "id": vehicle.id,
        "vehicle_number": vehicle.vehicle_number,
        "vehicle_type": vehicle.vehicle_type,
        "brand": vehicle.brand,
        "model": vehicle.model,
        "color": vehicle.color,
        "rfid_uid": vehicle.rfid_uid,
        "rfid_registered": bool(vehicle.rfid_uid),
    }