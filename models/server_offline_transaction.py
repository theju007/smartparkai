from datetime import datetime

from extensions import db


class ServerOfflineTransaction(db.Model):

    # Lives in the SERVER MySQL database. A historical record of every
    # offline transaction that was successfully synchronized from devices.
    __tablename__ = "server_offline_transactions"

    id = db.Column(db.Integer, primary_key=True)

    # Same unique ID as the local transaction - prevents duplicate sync.
    transaction_id = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True
    )

    user_id = db.Column(db.Integer, nullable=False, index=True)

    vehicle_number = db.Column(db.String(20), nullable=False)

    parking_id = db.Column(db.Integer, nullable=False)

    amount = db.Column(db.Numeric(10, 2), nullable=False)

    transaction_time = db.Column(db.DateTime, nullable=False)

    payment_method = db.Column(db.String(20), default="wallet")

    status = db.Column(db.String(30), default="SYNCED")

    synced_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )
