"""Seed script for the Offline Payment Module.

Creates sample users (if missing), gives them local offline wallet balances,
and mirrors those balances on the server (MySQL) copy. Optionally creates a
sample booking for testing the offline pay flow.

Prototype only: wallet balances are simulated values, no real money.

Usage:
    python seed_offline_test.py
"""
from datetime import datetime, timedelta

from app import app
from extensions import db, bcrypt
from models.user import User
from models.wallet import Wallet
from models.server_wallet import ServerWallet
from services import offline_payment as op
from services import sync_service as sync

# (name, email, phone, password, wallet_balance)
SAMPLE_USERS = [
    ("Rahul Sharma", "rahul@test.com", "9000000001", "Test@123", 500.00),
    ("Priya Patel", "priya@test.com", "9000000002", "Test@123", 100.00),
    ("Amit Verma", "amit@test.com", "9000000003", "Test@123", 0.00),
]


def seed():

    with app.app_context():

        # Ensure all database tables (local + server) exist.
        db.create_all(bind_key="offline")
        ServerWallet.__table__.create(db.engine, checkfirst=True)

        for name, email, phone, password, balance in SAMPLE_USERS:

            user = User.query.filter_by(email=email).first()

            if user is None:
                user = User(
                    name=name,
                    email=email,
                    phone=phone,
                    password=bcrypt.generate_password_hash(
                        password).decode("utf-8"),
                    role="User"
                )
                db.session.add(user)
                db.session.commit()
                db.session.refresh(user)
                print("Created user:", email)

            # Set local (offline SQLite) wallet balance.
            op.get_or_create_wallet(user.id)
            wallet = Wallet.query.filter_by(user_id=user.id).first()
            wallet.balance = round(balance, 2)
            wallet.last_updated = datetime.utcnow()
            db.session.commit()

            # Mirror on the server (MySQL) copy.
            sync.synchronize_server_wallet_for(user.id)

            print("  Wallet balance for %s set to Rs. %.2f" %
                  (email, balance))

        print("\nSeed complete. Sample users:")
        print("  rahul@test.com / Test@123  -> balance Rs. 500.00")
        print("  priya@test.com / Test@123   -> balance Rs. 100.00")
        print("  amit@test.com / Test@123    -> balance Rs.   0.00 (insufficient)")


if __name__ == "__main__":
    seed()
