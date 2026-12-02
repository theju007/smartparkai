from datetime import datetime

from extensions import db


class EntryLog(db.Model):
    __tablename__ = "entry_logs"

    id = db.Column(db.Integer, primary_key=True)

    booking_id = db.Column(
        db.Integer,
        db.ForeignKey("bookings.id"),
        nullable=True,
        index=True
    )

    session_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_sessions.id"),
        nullable=True,
        index=True
    )

    vehicle_number = db.Column(db.String(20))

    slot_number = db.Column(db.String(10))

    method = db.Column(db.String(10))

    entry_time = db.Column(db.DateTime, default=datetime.utcnow)
