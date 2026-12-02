from datetime import datetime

from extensions import db


class OfflineTransaction(db.Model):

    # This model lives in the LOCAL SQLite offline database (bind "offline").
    # It records every wallet payment made while the device may be offline.
    # NOTE: user_id / parking_id are NOT foreign keys - the SQLite offline
    # store is standalone and does not mirror the MySQL tables.
    __bind_key__ = "offline"
    __tablename__ = "offline_transactions"

    id = db.Column(db.Integer, primary_key=True)

    # Unique transaction ID used to prevent duplicate processing/sync.
    transaction_id = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        nullable=False,
        index=True
    )

    vehicle_number = db.Column(db.String(20), nullable=False)

    # References the parking booking that this offline payment settles.
    parking_id = db.Column(db.Integer, nullable=False)

    amount = db.Column(db.Numeric(10, 2), nullable=False)

    transaction_time = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # "wallet"
    payment_method = db.Column(db.String(20), default="wallet")

    # PAYMENT_SUCCESS -> OFFLINE_PENDING_SYNC -> SYNCED
    # PAYMENT_FAILED (used when validation fails)
    status = db.Column(
        db.Enum(
            "PAYMENT_SUCCESS",
            "OFFLINE_PENDING_SYNC",
            "SYNCED",
            "PAYMENT_FAILED"
        ),
        default="OFFLINE_PENDING_SYNC",
        nullable=False
    )

    sync_time = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return (
            f"<OfflineTransaction tx={self.transaction_id} "
            f"status={self.status}>"
        )
