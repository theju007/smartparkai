"""Secure QR generation for SmartPark AI bookings.

The QR code contains only a verification URL with a random bearer token.
MySQL stores a SHA-256 hash of that token, never the raw value. This keeps
the QR free of personal/payment information and makes each pass single-use.
"""

import hashlib
import os
import secrets
from datetime import datetime
from urllib.parse import quote

import qrcode
from flask import current_app


def generate_raw_token():
    return secrets.token_urlsafe(32)


def hash_token(raw_token):
    return hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()


def _qr_folder():
    folder = current_app.config.get("QR_CODE_FOLDER")
    if not folder:
        folder = os.path.join(
            current_app.root_path,
            "static",
            "qr_codes"
        )
    return folder


def build_entry_url(raw_token, base_url=None):
    base = (base_url or current_app.config.get("PUBLIC_BASE_URL") or "").rstrip("/")
    if not base:
        base = "http://127.0.0.1:5000"
    return "{}/entry/scan?token={}".format(base, quote(raw_token))


def qr_image_path(booking):
    if not booking.qr_filename:
        return None
    return os.path.join(_qr_folder(), booking.qr_filename)


def create_or_refresh_booking_qr(booking, base_url=None):
    """Create a new token + QR image for a booking.

    Returns the raw token so the caller can display it once if needed.
    The caller is responsible for committing the booking changes.
    """
    if booking.id is None:
        raise ValueError("Booking must be flushed before generating a QR code")

    folder = _qr_folder()
    os.makedirs(folder, exist_ok=True)

    raw_token = generate_raw_token()
    filename = "booking_{}_{}.png".format(
        booking.id,
        secrets.token_hex(6)
    )
    path = os.path.join(folder, filename)

    image = qrcode.make(build_entry_url(raw_token, base_url=base_url))
    image.save(path)

    old_filename = booking.qr_filename

    booking.qr_token_hash = hash_token(raw_token)
    booking.qr_token_created_at = datetime.utcnow()
    booking.qr_filename = filename

    if old_filename and old_filename != filename:
        old_path = os.path.join(folder, old_filename)
        try:
            if os.path.exists(old_path):
                os.remove(old_path)
        except OSError:
            current_app.logger.warning(
                "Could not remove old QR image %s", old_path
            )

    return raw_token


def regenerate_for_existing_bookings(apply=False):
    """Regenerate QR passes for active paid bookings.

    Returns a list of result dictionaries. When apply=False nothing is
    written; the function only reports which bookings would change.
    """
    from models.booking import Booking

    bookings = (
        Booking.query
        .filter(
            Booking.status == "Booked",
            Booking.payment_status == "Paid"
        )
        .order_by(Booking.id.asc())
        .all()
    )

    results = []

    for booking in bookings:
        if not apply:
            results.append({
                "booking_id": booking.id,
                "slot_number": (
                    booking.slot.slot_number if booking.slot else None
                ),
                "old_qr": booking.qr_filename,
                "action": "would_regenerate",
            })
            continue

        old_qr = booking.qr_filename

        try:
            create_or_refresh_booking_qr(booking)
            results.append({
                "booking_id": booking.id,
                "slot_number": (
                    booking.slot.slot_number if booking.slot else None
                ),
                "old_qr": old_qr,
                "action": "regenerated",
            })
        except Exception as exc:  # noqa: BLE001
            results.append({
                "booking_id": booking.id,
                "slot_number": (
                    booking.slot.slot_number if booking.slot else None
                ),
                "old_qr": booking.qr_filename,
                "action": "failed",
                "error": str(exc),
            })

    return results
