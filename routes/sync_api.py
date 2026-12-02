"""Sync API endpoint for the Offline Payment Module.

This endpoint simulates the "Backend Synchronization / Server Database" step.
A device (or the app itself) sends its pending offline transactions here once
internet connectivity is available; the server records them in MySQL and
returns an acknowledgement which the device uses to mark them SYNCED.

Server-side duplicate prevention is enforced via the unique transaction_id.
"""
from datetime import datetime

from flask import Blueprint, request, jsonify

from extensions import db
from models.server_wallet import ServerWallet
from models.server_offline_transaction import ServerOfflineTransaction

sync_api = Blueprint("sync_api", __name__, url_prefix="/api/offline")


@sync_api.route("/sync", methods=["POST"])
def sync_transactions():
    """Accept a batch of offline transactions from a device.

    Expected JSON payload:
    {
      "user_id": 1,
      "transactions": [
        {"transaction_id": "...", "vehicle_number": "...",
         "parking_id": 1, "amount": 30.0,
         "transaction_time": "2026-01-01T10:00:00"}
      ]
    }

    Each transaction is recorded in the server MySQL database only if it does
    not already exist (duplicate prevention). Returns per-transaction results.
    """
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    transactions = data.get("transactions") or []

    if not user_id or not transactions:
        return jsonify({"error": "user_id and transactions are required.",
                        "synced": 0}), 400

    results = []
    synced_count = 0

    for tx in transactions:
        txn_id = tx.get("transaction_id")
        if not txn_id:
            results.append({"transaction_id": None,
                            "status": "failed",
                            "error": "missing transaction_id"})
            continue

        existing = ServerOfflineTransaction.query.filter_by(
            transaction_id=txn_id).first()
        if existing:
            results.append({"transaction_id": txn_id,
                            "status": "already_synced",
                            "duplicate": False})
            continue

        try:
            amount = float(tx.get("amount", 0))
            server_tx = ServerOfflineTransaction(
                transaction_id=txn_id,
                user_id=user_id,
                vehicle_number=tx.get("vehicle_number", ""),
                parking_id=tx.get("parking_id", 0),
                amount=round(amount, 2),
                transaction_time=datetime.utcnow(),
                payment_method="wallet",
                status="SYNCED",
                synced_at=datetime.utcnow()
            )
            db.session.add(server_tx)

            wallet = ServerWallet.query.filter_by(user_id=user_id).first()
            if wallet is None:
                wallet = ServerWallet(user_id=user_id, balance=0.00)
                db.session.add(wallet)
            wallet.balance = max(0.00, round(
                float(wallet.balance) - amount, 2))
            wallet.last_updated = datetime.utcnow()

            db.session.commit()
            synced_count += 1
            results.append({"transaction_id": txn_id,
                            "status": "synced",
                            "duplicate": False})
        except Exception as exc:  # noqa: BLE001
            db.session.rollback()
            results.append({"transaction_id": txn_id,
                            "status": "failed",
                            "error": str(exc)})

    return jsonify({"synced": synced_count,
                    "received": len(transactions),
                    "results": results})


@sync_api.route("/status", methods=["GET"])
def status():
    """Simple health/connectivity check endpoint used by the offline module."""
    return jsonify({"status": "ok", "service": "offline-payment-sync"})
