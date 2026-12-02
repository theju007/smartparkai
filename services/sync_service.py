"""Synchronization service for the Offline Payment Module.

Handles pushing locally-stored offline transactions (SQLite) to the server
database (MySQL) once internet connectivity is available, and preventing
duplicate transactions during synchronization.
"""
from datetime import datetime

from extensions import db
from models.server_wallet import ServerWallet
from models.server_offline_transaction import ServerOfflineTransaction
from services import offline_payment as op


def _server_wallet(user_id):
    return ServerWallet.query.filter_by(user_id=user_id).first()


def _server_transaction(transaction_id):
    return ServerOfflineTransaction.query.filter_by(
        transaction_id=transaction_id).first()


def server_transaction_exists(transaction_id) -> bool:
    return _server_transaction(transaction_id) is not None


def synchronize_transaction(local_tx) -> dict:
    """Push a single local offline transaction to the server.

    Idempotent: if the transaction is already present on the server it is
    simply confirmed as synced (no duplicate row, no double deduction).
    Returns a result dict.
    """
    txn_id = local_tx.transaction_id

    # Duplicate prevention on the server side.
    if server_transaction_exists(txn_id):
        op.mark_synced(txn_id)
        return {"transaction_id": txn_id, "status": "already_synced",
                "duplicate": False}

    server_tx = ServerOfflineTransaction(
        transaction_id=txn_id,
        user_id=local_tx.user_id,
        vehicle_number=local_tx.vehicle_number,
        parking_id=local_tx.parking_id,
        amount=float(local_tx.amount),
        transaction_time=local_tx.transaction_time,
        payment_method=local_tx.payment_method,
        status=op.PaymentStatus.SYNCED,
        synced_at=datetime.utcnow()
    )
    db.session.add(server_tx)

    # Mirror the wallet balance change on the server copy.
    wallet = _server_wallet(local_tx.user_id)
    if wallet is None:
        wallet = ServerWallet(user_id=local_tx.user_id, balance=0.00)
        db.session.add(wallet)
    wallet.balance = max(0.00, round(
        float(wallet.balance) - float(local_tx.amount), 2))
    wallet.last_updated = datetime.utcnow()

    db.session.commit()

    op.mark_synced(txn_id, datetime.utcnow())
    return {"transaction_id": txn_id, "status": "synced",
            "duplicate": False}


def synchronize_pending(user_id=None) -> dict:
    """Synchronize all pending offline transactions to the server."""
    pending = op.pending_transactions(user_id=user_id)
    results = []
    synced_count = 0

    for tx in pending:
        try:
            result = synchronize_transaction(tx)
            results.append(result)
            synced_count += 1
        except Exception as exc:  # noqa: BLE001
            # A failed sync must not abort the whole batch; it is retried
            # on the next sync attempt.
            results.append({"transaction_id": tx.transaction_id,
                            "status": "failed", "error": str(exc)})

    return {"synced": synced_count, "pending": len(pending),
            "results": results}


def synchronize_server_wallet_for(user_id) -> None:
    """(Re)create the server copy of a user's local wallet balance."""
    local_wallet = op.get_or_create_wallet(user_id)
    wallet = _server_wallet(user_id)
    if wallet is None:
        wallet = ServerWallet(user_id=user_id, balance=0.00)
        db.session.add(wallet)
    wallet.balance = float(local_wallet.balance)
    wallet.last_updated = datetime.utcnow()
    db.session.commit()
