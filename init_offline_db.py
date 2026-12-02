"""Initialize the Offline Payment Module database tables.

Creates:
- Local SQLite tables (offline bind): wallets, offline_transactions
- Server MySQL tables: server_wallets, server_offline_transactions

It does NOT modify/remove any existing SmartPark AI tables.

Usage:
    python init_offline_db.py
"""
from app import app
from extensions import db
from models.wallet import Wallet
from models.offline_transaction import OfflineTransaction
from models.server_wallet import ServerWallet
from models.server_offline_transaction import ServerOfflineTransaction


def init():
    with app.app_context():
        # Create the offline (SQLite) tables.
        db.create_all(bind_key="offline")

        # Create the server (MySQL) tables explicitly (idempotent,
        # checkfirst=True ensures existing tables are left untouched).
        ServerWallet.__table__.create(db.engine, checkfirst=True)
        ServerOfflineTransaction.__table__.create(db.engine, checkfirst=True)

        print("Offline Payment Module database tables ready.")
        print("- SQLite (local): wallets, offline_transactions")
        print("- MySQL (server): server_wallets, "
              "server_offline_transactions")


if __name__ == "__main__":
    init()
