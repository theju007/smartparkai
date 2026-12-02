from datetime import datetime

from extensions import db


class Wallet(db.Model):

    # This model lives in the LOCAL SQLite offline database (bind "offline").
    # It is the device-side source of truth for an offline prepaid wallet.
    # NOTE: user_id is deliberately NOT a foreign key - the SQLite offline
    # store is standalone and does not mirror the MySQL "users" table.
    __bind_key__ = "offline"
    __tablename__ = "wallets"

    wallet_id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        unique=True,
        nullable=False
    )

    # Balance is tracked as a non-negative fractional amount (e.g. 150.00)
    balance = db.Column(db.Numeric(10, 2), default=0.00, nullable=False)

    last_updated = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def __repr__(self):
        return (
            f"<Wallet wallet_id={self.wallet_id} "
            f"balance={self.balance}>"
        )
