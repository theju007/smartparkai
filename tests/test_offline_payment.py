"""Automated tests for the Offline Payment Module.

Covers the 10 required test cases:

1. Successful offline payment
2. Insufficient wallet balance
3. Payment while internet is unavailable
4. Payment synchronization after internet returns
5. Duplicate transaction prevention
6. Failed synchronization and retry
7. Multiple pending offline transactions
8. Wallet balance update
9. Correct parking fee calculation
10. Receipt generation

These tests are fully ISOLATED: they build their own Flask app backed by
temporary SQLite databases (both the primary and the "offline" bind) in a
temp folder, so they never touch the real MySQL server database or the real
local wallet data.

Run with:
    python -m pytest tests/test_offline_payment.py -v
"""
import os
import tempfile
from datetime import datetime

import pytest

# IMPORTANT: use the single module-level app (from app), then redirect BOTH
# its database URIs to temporary SQLite files BEFORE any query runs. This
# guarantees the test process never connects to or modifies the real MySQL
# database or the real local wallet file.
from app import app as real_app
from extensions import db
from models.wallet import Wallet
from models.offline_transaction import OfflineTransaction
from models.server_wallet import ServerWallet
from models.server_offline_transaction import ServerOfflineTransaction
from services import offline_payment as op
from services import sync_service as sync
from services.sync_service import synchronize_transaction as real_sync


_TMP = tempfile.mkdtemp(prefix="smartpark_offline_test_")
_PRIMARY_DB = os.path.join(_TMP, "primary.db").replace(os.sep, "/")
_OFFLINE_DB = os.path.join(_TMP, "offline.db").replace(os.sep, "/")

# Redirect the app to temp SQLite databases for the whole test session.
real_app.config["TESTING"] = True
real_app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + _PRIMARY_DB
real_app.config["SQLALCHEMY_BINDS"]["offline"] = "sqlite:///" + _OFFLINE_DB


@pytest.fixture(scope="session")
def app():
    with real_app.app_context():
        db.create_all()
        db.create_all(bind_key="offline")
    yield real_app
    with real_app.app_context():
        db.session.remove()


@pytest.fixture(autouse=True)
def clean_tables(app):
    with app.app_context():
        db.drop_all(bind_key="offline")
        db.create_all(bind_key="offline")
        ServerWallet.query.delete()
        ServerOfflineTransaction.query.delete()
        db.session.commit()
    yield


def make_wallet(user_id, balance):
    w = Wallet(user_id=user_id, balance=balance,
               last_updated=datetime.utcnow())
    db.session.add(w)
    db.session.commit()
    return w


# ---------------------------------------------------------------------------
# 1. Successful offline payment
# ---------------------------------------------------------------------------

def test_successful_offline_payment(app):
    with app.app_context():
        make_wallet(user_id=1, balance=500.00)
        tx = op.record_offline_payment(
            user_id=1, vehicle_number="KA-01-AB-1234",
            parking_id=10, amount=60.00)
        assert tx is not None
        assert tx.status == op.PaymentStatus.PENDING_SYNC
        assert float(op.get_wallet_balance(1)) == 440.00
        assert op.transaction_exists(tx.transaction_id)


# ---------------------------------------------------------------------------
# 2. Insufficient wallet balance
# ---------------------------------------------------------------------------

def test_insufficient_wallet_balance(app):
    with app.app_context():
        make_wallet(user_id=2, balance=10.00)
        with pytest.raises(ValueError) as exc:
            op.record_offline_payment(
                user_id=2, vehicle_number="KA-01-AB-1234",
                parking_id=10, amount=60.00)
        assert "Insufficient Wallet Balance" in str(exc.value)
        assert float(op.get_wallet_balance(2)) == 10.00
        assert op.pending_transactions(user_id=2) == []


# ---------------------------------------------------------------------------
# 3. Payment while internet is unavailable
# ---------------------------------------------------------------------------

def test_payment_offline_no_internet(app):
    with app.app_context():
        make_wallet(user_id=3, balance=200.00)
        # The service never contacts the network; it records locally.
        tx = op.record_offline_payment(
            user_id=3, vehicle_number="RJ-14-XX-9999",
            parking_id=15, amount=30.00)
        assert tx.status == op.PaymentStatus.PENDING_SYNC
        assert float(op.get_wallet_balance(3)) == 170.00
        assert sync.server_transaction_exists(tx.transaction_id) is False


# ---------------------------------------------------------------------------
# 4. Payment synchronization after internet returns
# ---------------------------------------------------------------------------

def test_synchronization_after_internet_returns(app):
    with app.app_context():
        make_wallet(user_id=4, balance=100.00)
        tx = op.record_offline_payment(
            user_id=4, vehicle_number="KA-05-MN-2222",
            parking_id=20, amount=40.00)
        assert tx.status == op.PaymentStatus.PENDING_SYNC
        result = sync.synchronize_pending(user_id=4)
        assert result["synced"] == 1
        updated = OfflineTransaction.query.filter_by(
            transaction_id=tx.transaction_id).first()
        assert updated.status == op.PaymentStatus.SYNCED
        assert updated.sync_time is not None
        assert sync.server_transaction_exists(tx.transaction_id) is True


# ---------------------------------------------------------------------------
# 5. Duplicate transaction prevention
# ---------------------------------------------------------------------------

def test_duplicate_transaction_prevention(app):
    with app.app_context():
        make_wallet(user_id=5, balance=100.00)
        tx = op.record_offline_payment(
            user_id=5, vehicle_number="MH-12-TY-8888",
            parking_id=25, amount=30.00)
        sync.synchronize_pending(user_id=5)
        assert sync.server_transaction_exists(tx.transaction_id) is True

        before = ServerOfflineTransaction.query.filter_by(
            transaction_id=tx.transaction_id).count()
        sync.synchronize_pending(user_id=5)
        after = ServerOfflineTransaction.query.filter_by(
            transaction_id=tx.transaction_id).count()
        assert before == 1
        assert after == 1


# ---------------------------------------------------------------------------
# 6. Failed synchronization and retry
# ---------------------------------------------------------------------------

def test_failed_sync_and_retry(app, monkeypatch):
    with app.app_context():
        make_wallet(user_id=6, balance=200.00)
        tx = op.record_offline_payment(
            user_id=6, vehicle_number="GJ-01-KL-4444",
            parking_id=30, amount=50.00)

        def _boom(*args, **kwargs):
            raise RuntimeError("server unreachable")
        monkeypatch.setattr(sync, "synchronize_transaction", _boom)

        result = sync.synchronize_pending(user_id=6)
        assert result["synced"] == 0
        assert all(r["status"] == "failed" for r in result["results"])

        still = OfflineTransaction.query.filter_by(
            transaction_id=tx.transaction_id).first()
        assert still.status == op.PaymentStatus.PENDING_SYNC

        monkeypatch.setattr(sync, "synchronize_transaction", real_sync)
        result2 = sync.synchronize_pending(user_id=6)
        assert result2["synced"] == 1
        assert OfflineTransaction.query.filter_by(
            transaction_id=tx.transaction_id).first().status == \
            op.PaymentStatus.SYNCED


# ---------------------------------------------------------------------------
# 7. Multiple pending offline transactions
# ---------------------------------------------------------------------------

def test_multiple_pending_transactions(app):
    with app.app_context():
        make_wallet(user_id=7, balance=300.00)
        t1 = op.record_offline_payment(
            user_id=7, vehicle_number="KA-01-AA-1111", parking_id=1,
            amount=30.00)
        t2 = op.record_offline_payment(
            user_id=7, vehicle_number="KA-01-AA-1111", parking_id=2,
            amount=60.00)
        t3 = op.record_offline_payment(
            user_id=7, vehicle_number="KA-01-AA-1111", parking_id=3,
            amount=90.00)
        assert len(op.pending_transactions(user_id=7)) == 3
        result = sync.synchronize_pending(user_id=7)
        assert result["synced"] == 3
        for tid in (t1.transaction_id, t2.transaction_id, t3.transaction_id):
            assert OfflineTransaction.query.filter_by(
                transaction_id=tid).first().status == op.PaymentStatus.SYNCED


# ---------------------------------------------------------------------------
# 8. Wallet balance update
# ---------------------------------------------------------------------------

def test_wallet_balance_update(app):
    with app.app_context():
        make_wallet(user_id=8, balance=1000.00)
        op.record_offline_payment(
            user_id=8, vehicle_number="AP-07-BC-5555",
            parking_id=40, amount=250.50)
        assert float(op.get_wallet_balance(8)) == 749.50

        w = Wallet.query.filter_by(user_id=8).first()
        w.balance = round(float(w.balance) + 100.00, 2)
        db.session.commit()
        assert float(op.get_wallet_balance(8)) == 849.50

        op.record_offline_payment(
            user_id=8, vehicle_number="AP-07-BC-5555",
            parking_id=40, amount=50.00)
        op.record_offline_payment(
            user_id=8, vehicle_number="AP-07-BC-5555",
            parking_id=40, amount=799.50)
        assert float(op.get_wallet_balance(8)) == 0.00


# ---------------------------------------------------------------------------
# 9. Correct parking fee calculation
# ---------------------------------------------------------------------------

def test_parking_fee_calculation(app):
    entry = datetime(2026, 1, 1, 9, 0, 0)
    assert op.calculate_parking_fee(entry, datetime(2026, 1, 1, 10, 0, 0)) == 100.0
    assert op.calculate_parking_fee(entry, datetime(2026, 1, 1, 10, 30, 0)) == 200.0
    assert op.calculate_parking_fee(entry, datetime(2026, 1, 1, 12, 0, 0)) == 300.0
    with pytest.raises(ValueError):
        op.calculate_parking_fee(datetime(2026, 1, 1, 10, 0, 0), entry)


# ---------------------------------------------------------------------------
# 10. Receipt generation
# ---------------------------------------------------------------------------

def test_receipt_generation(app):
    with app.app_context():
        make_wallet(user_id=9, balance=120.00)
        tx = op.record_offline_payment(
            user_id=9, vehicle_number="TN-09-DE-7777",
            parking_id=50, amount=100.00)
        wallet = Wallet.query.filter_by(user_id=9).first()
        receipt = op.generate_receipt(tx, wallet)
        assert receipt["transaction_id"] == tx.transaction_id
        assert receipt["vehicle_number"] == "TN-09-DE-7777"
        assert "Rs. 100.00" in receipt["amount"]
        assert receipt["status"] == op.PaymentStatus.PENDING_SYNC
        assert receipt["balance_after"] == 20.00
        assert receipt["transaction_time"] is not None
