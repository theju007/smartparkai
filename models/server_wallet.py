from datetime import datetime

from extensions import db


class ServerWallet(db.Model):

    # Lives in the SERVER MySQL database. Mirrors the local wallet balance
    # so that the server has its own copy of each user's offline wallet.
    __tablename__ = "server_wallets"

    wallet_id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        unique=True,
        nullable=False
    )

    balance = db.Column(db.Numeric(10, 2), default=0.00, nullable=False)

    last_updated = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )
