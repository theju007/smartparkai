from datetime import datetime

from extensions import db


class ParkingSession(db.Model):
    """A parking visit for an RFID vehicle without an online booking."""

    __tablename__ = "parking_sessions"

    id = db.Column(db.Integer, primary_key=True)

    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey("vehicles.id"),
        nullable=False,
        index=True,
    )

    slot_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_slots.id"),
        nullable=False,
        index=True,
    )

    entry_type = db.Column(
        db.String(10),
        nullable=False,
        default="RFID",
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="ACTIVE",
        index=True,
    )

    payment_status = db.Column(
        db.String(20),
        nullable=False,
        default="PENDING",
    )

    entry_time = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
    )

    exit_time = db.Column(db.DateTime, nullable=True)
    exit_requested_at = db.Column(db.DateTime, nullable=True)
    duration_minutes = db.Column(db.Integer, nullable=True)
    parking_fee = db.Column(db.Numeric(10, 2), nullable=True)

    entry_device_id = db.Column(db.String(50), nullable=True)
    exit_device_id = db.Column(db.String(50), nullable=True)
    payment_transaction_id = db.Column(db.String(64), nullable=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.now,
    )

    vehicle = db.relationship("Vehicle")
    slot = db.relationship("ParkingSlot")
