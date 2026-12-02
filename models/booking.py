from datetime import datetime
from extensions import db


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Keys
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )
    # Relationship
    user = db.relationship(
        "User",
        backref="bookings"
    )

    slot_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_slots.id"),
        nullable=False
    )

    # Relationship
    slot = db.relationship(
        "ParkingSlot",
        backref="bookings"
    )
    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey("vehicles.id"),
        nullable=False
    )
    vehicle = db.relationship(
        "Vehicle",
        backref="bookings"
    )

    # Booking Details
    booking_date = db.Column(
        db.Date,
        nullable=False
    )

    entry_time = db.Column(
        db.DateTime,
        nullable=False
    )

    exit_time = db.Column(
        db.DateTime,
        nullable=False
    )

    # Booking Status
    status = db.Column(
        db.Enum("Booked", "Cancelled", "Completed"),
        default="Booked"
    )

    # QR Code Image Filename
    qr_filename = db.Column(
        db.String(255)
    )

    # Secure QR entry token. Only the SHA-256 hash is stored; the raw
    # token lives inside the QR code and is never persisted.
    qr_token_hash = db.Column(
        db.String(64),
        unique=True,
        index=True,
        nullable=True
    )

    qr_token_created_at = db.Column(
        db.DateTime,
        nullable=True
    )

    # Entry audit fields. A booking can only be used for entry once.
    entry_recorded_at = db.Column(
        db.DateTime,
        nullable=True
    )

    entry_method = db.Column(
        db.String(10),
        nullable=True
    )

    # Exit audit fields. A booking can only be exited once.
    exit_recorded_at = db.Column(
        db.DateTime,
        nullable=True
    )

    exit_method = db.Column(
        db.String(10),
        nullable=True
    )

    # Parking Fee
    parking_fee = db.Column(
        db.Numeric(10, 2),
        default=0
    )
    payment_id = db.Column(db.String(150))

    payment_status = db.Column(
        db.Enum(
            "Pending",
            "Paid",
            "Failed",
            "Refunded"
        ),
        default="Pending"
    )

    payment_method = db.Column(
        db.String(50)
    )

    # Record Creation Time
    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )
