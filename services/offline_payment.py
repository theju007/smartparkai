"""Offline payment module - core business logic.

Dedicated to the Offline Payment Module of SmartPark AI.

- Parking fee calculation (mirrors SmartPark AI's logic)
- Local (SQLite) prepaid wallet operations
- Unique transaction ID generation
- Balance validation & safe deduction (never negative)
- Duplicate transaction prevention
- Offline transaction recording (OFFLINE_PENDING_SYNC)
- Receipt generation
- Server-side (MySQL) helpers used by the sync API
"""
import math
import uuid
from datetime import datetime, timedelta

from extensions import db
from models.wallet import Wallet
from models.offline_transaction import OfflineTransaction

RATE_PER_HOUR = 100
MIN_FEE = 100


class PaymentStatus:
    SUCCESS = "PAYMENT_SUCCESS"
    PENDING_SYNC = "OFFLINE_PENDING_SYNC"
    SYNCED = "SYNCED"
    FAILED = "PAYMENT_FAILED"


def generate_transaction_id() -> str:
    return "TXN-" + uuid.uuid4().hex.upper()


def calculate_parking_duration(entry_time, exit_time) -> timedelta:
    if not entry_time or not exit_time:
        raise ValueError("Entry and exit time are required.")
    duration = exit_time - entry_time
    if duration.total_seconds() < 0:
        raise ValueError("Exit time cannot be before entry time.")
    return duration


def calculate_parking_fee(entry_time, exit_time, rate_per_hour=RATE_PER_HOUR,
                          min_fee=MIN_FEE) -> float:
    duration = calculate_parking_duration(entry_time, exit_time)
    hours = duration.total_seconds() / 3600
    fee = math.ceil(hours) * rate_per_hour
    return round(max(min_fee, float(fee)), 2)


def get_or_create_wallet(user_id) -> Wallet:
    wallet = Wallet.query.filter_by(user_id=user_id).first()
    if wallet is None:
        wallet = Wallet(user_id=user_id, balance=0.00,
                        last_updated=datetime.utcnow())
        db.session.add(wallet)
        db.session.commit()
        db.session.refresh(wallet)
    return wallet


def get_wallet_balance(user_id) -> float:
    wallet = Wallet.query.filter_by(user_id=user_id).first()
    return float(wallet.balance) if wallet else 0.0


def validate_transaction_amount(amount) -> float:
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        raise ValueError("Invalid transaction amount.")
    if amount <= 0:
        raise ValueError("Transaction amount must be greater than zero.")
    return round(amount, 2)


def record_offline_payment(user_id, vehicle_number, parking_id, amount):
    """Perform an offline wallet payment.

    Validates amount, checks balance before deduction, deducts locally,
    generates a unique transaction ID and saves the transaction locally
    with status OFFLINE_PENDING_SYNC.

    Raises ValueError on insufficient balance or invalid amount. Never
    produces a negative wallet balance.
    """
    amount = validate_transaction_amount(amount)

    wallet = get_or_create_wallet(user_id)
    balance = float(wallet.balance)

    if balance < amount:
        raise ValueError("Insufficient Wallet Balance")

    transaction_id = generate_transaction_id()

    tx = OfflineTransaction(
        transaction_id=transaction_id,
        user_id=user_id,
        vehicle_number=vehicle_number,
        parking_id=parking_id,
        amount=amount,
        transaction_time=datetime.utcnow(),
        payment_method="wallet",
        status=PaymentStatus.PENDING_SYNC
    )

    wallet.balance = round(balance - amount, 2)
    wallet.last_updated = datetime.utcnow()

    db.session.add(tx)
    db.session.commit()
    db.session.refresh(tx)
    return tx


def transaction_exists(transaction_id) -> bool:
    if not transaction_id:
        return False
    return OfflineTransaction.query.filter_by(
        transaction_id=transaction_id).first() is not None


def mark_synced(transaction_id, sync_time=None) -> OfflineTransaction:
    tx = OfflineTransaction.query.filter_by(
        transaction_id=transaction_id).first()
    if tx is None:
        raise ValueError("Transaction not found")
    if tx.status == PaymentStatus.SYNCED:
        return tx
    tx.status = PaymentStatus.SYNCED
    tx.sync_time = sync_time or datetime.utcnow()
    db.session.commit()
    db.session.refresh(tx)
    return tx


def generate_receipt(tx, wallet=None):
    return {
        "transaction_id": tx.transaction_id,
        "user_id": tx.user_id,
        "vehicle_number": tx.vehicle_number,
        "parking_id": tx.parking_id,
        "amount": "Rs. {:.2f}".format(float(tx.amount)),
        "transaction_time": tx.transaction_time,
        "payment_method": tx.payment_method,
        "status": tx.status,
        "sync_time": tx.sync_time,
        "balance_after": (float(wallet.balance)
                          if wallet is not None else None),
    }


def pending_transactions(user_id=None):
    query = OfflineTransaction.query.filter_by(
        status=PaymentStatus.PENDING_SYNC)
    if user_id is not None:
        query = query.filter_by(user_id=user_id)
    return query.order_by(OfflineTransaction.id.asc()).all()
