"""Regenerate secure QR passes for active paid bookings.

Usage:
    python scripts/regenerate_qr_tokens.py
    python scripts/regenerate_qr_tokens.py --apply

Without --apply the script only reports what would change. With --apply it
backs up old QR images and replaces them with secure token URLs.
"""

import argparse
import os
import shutil
import sys
from datetime import datetime

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
)

from app import app
from extensions import db
from services import qr_service


def backup_old_qr(booking):
    if not booking.qr_filename:
        return None

    folder = app.config.get("QR_CODE_FOLDER")
    source = os.path.join(folder, booking.qr_filename)

    if not os.path.exists(source):
        return None

    backup_dir = os.path.join(
        folder,
        "backup_" + datetime.now().strftime("%Y%m%d_%H%M%S"),
    )
    os.makedirs(backup_dir, exist_ok=True)

    destination = os.path.join(backup_dir, booking.qr_filename)
    shutil.copy2(source, destination)
    return destination


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually regenerate QR images (default is dry-run)",
    )
    args = parser.parse_args()

    with app.app_context():
        results = qr_service.regenerate_for_existing_bookings(
            apply=False
        )

        if not results:
            print("No active paid bookings found.")
            return

        if not args.apply:
            print("Dry run: {} booking(s) would be regenerated.".format(
                len(results)
            ))
            for row in results:
                print(
                    "  booking {id} | slot {slot} | old QR: {old}".format(
                        id=row["booking_id"],
                        slot=row["slot_number"],
                        old=row["old_qr"],
                    )
                )
            print("\nRun with --apply to regenerate the QR images.")
            return

        from models.booking import Booking

        bookings = (
            Booking.query
            .filter(
                Booking.status == "Booked",
                Booking.payment_status == "Paid",
            )
            .order_by(Booking.id.asc())
            .all()
        )

        regenerated = 0

        for booking in bookings:
            backup_old_qr(booking)
            try:
                qr_service.create_or_refresh_booking_qr(booking)
                db.session.commit()
                regenerated += 1
                print("Regenerated booking {}".format(booking.id))
            except Exception as exc:  # noqa: BLE001
                db.session.rollback()
                print("Failed booking {}: {}".format(booking.id, exc))

        print("\nDone. {} QR pass(es) regenerated.".format(regenerated))


if __name__ == "__main__":
    main()
