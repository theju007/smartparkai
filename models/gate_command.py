from datetime import datetime

from extensions import db


class GateCommand(db.Model):
    """Database-backed command queue for the ESP32 gate controller.

    The phone/backend never talks to the ESP32 directly. A successful QR
    authorization creates a PENDING command; the ESP32 polls for it, opens
    the servo, and acknowledges it.
    """

    __tablename__ = "gate_commands"

    id = db.Column(db.Integer, primary_key=True)

    device_id = db.Column(
        db.String(50),
        nullable=False,
        default="esp32-01",
        index=True
    )

    command = db.Column(
        db.String(30),
        nullable=False,
        default="OPEN_GATE"
    )

    booking_id = db.Column(
        db.Integer,
        db.ForeignKey("bookings.id"),
        nullable=True,
        index=True
    )

    booking = db.relationship("Booking")

    session_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_sessions.id"),
        nullable=True,
        index=True
    )

    parking_session = db.relationship("ParkingSession")

    status = db.Column(
        db.Enum("PENDING", "SENT", "ACKED", "FAILED", "EXPIRED"),
        nullable=False,
        default="PENDING",
        index=True
    )

    message = db.Column(db.String(255))

    created_at = db.Column(
        db.DateTime,
        default=datetime.now,
        nullable=False
    )

    delivered_at = db.Column(db.DateTime, nullable=True)

    acked_at = db.Column(db.DateTime, nullable=True)

    expires_at = db.Column(db.DateTime, nullable=True)
