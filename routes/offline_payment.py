"""Offline Payment Module routes for SmartPark AI.

Provides the user-facing pages and actions of the offline prepaid-wallet
payment feature:

- /offline-payment            -> gateway page (init wallet, show balance)
- /offline-payment/pay        -> perform an offline wallet payment
- /offline-payment/sync       -> synchronize pending transactions
- /offline-payment/history    -> list the user's offline transactions
- /offline-payment/receipt/<id> -> printable receipt
"""
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    session,
)
from flask_login import login_required, current_user

from extensions import db
from models.booking import Booking
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from models.wallet import Wallet
from models.offline_transaction import OfflineTransaction
from services import offline_payment as op
from services import sync_service as sync
from services import qr_service
from utils.connectivity import backend_reachable

offline_payment = Blueprint(
    "offline_payment",
    __name__,
    url_prefix="/offline-payment"
)


@offline_payment.route("")
@login_required
def index():
    """Gateway / landing page for offline payment.

    Ensures the user has a local wallet, detects connectivity and shows the
    wallet balance plus parking fee and the "Pay Offline" button.
    """
    op.get_or_create_wallet(current_user.id)
    balance = op.get_wallet_balance(current_user.id)

    pending = op.pending_transactions(user_id=current_user.id)
    online = backend_reachable()

    # Slot booking started from the parking layout / checkout page?
    pending_booking = session.get("booking")

    vehicle_number = request.args.get("vehicle_number", "")
    if pending_booking and not vehicle_number:
        vehicle = Vehicle.query.get(pending_booking.get("vehicle_id"))
        if vehicle is not None:
            vehicle_number = vehicle.vehicle_number

    return render_template(
        "offline_payment/index.html",
        balance=balance,
        vehicle_number=vehicle_number,
        parking_id=request.args.get("parking_id", ""),
        amount=request.args.get("amount", ""),
        pending=pending,
        online=online,
        pending_booking=pending_booking
    )


@offline_payment.route("/pay", methods=["POST"])
@login_required
def pay():
    """Perform an offline wallet payment.

    Reads vehicle number, parking id and amount from the form, validates the
    wallet balance and records the transaction locally with status
    OFFLINE_PENDING_SYNC. No internet connection is required.
    """
    vehicle_number = (request.form.get("vehicle_number") or "").strip()
    parking_id_raw = request.form.get("parking_id", "")
    amount_raw = request.form.get("amount", "")

    try:
        parking_id = int(parking_id_raw)
    except (TypeError, ValueError):
        parking_id = 0

    # If amount is not supplied, compute it from the parking booking.
    try:
        amount = float(amount_raw)
    except (TypeError, ValueError):
        amount = None

    if amount is None and parking_id > 0:
        booking = Booking.query.get(parking_id)
        if booking is not None:
            duration = op.calculate_parking_duration(
                booking.entry_time, booking.exit_time)
            amount = op.calculate_parking_fee(
                booking.entry_time, booking.exit_time)
        else:
            amount = None

    if amount is None or amount <= 0:
        flash("Unable to determine the parking fee. "
              "Please provide a valid amount.", "danger")
        return redirect(url_for("offline_payment.index"))

    if amount < op.MIN_FEE:
        flash(
            "Minimum parking fee is Rs. {:.2f}.".format(op.MIN_FEE),
            "danger"
        )
        return redirect(url_for("offline_payment.index"))

    if not vehicle_number:
        flash("Vehicle number is required.", "danger")
        return redirect(url_for("offline_payment.index"))

    try:
        tx = op.record_offline_payment(
            user_id=current_user.id,
            vehicle_number=vehicle_number,
            parking_id=parking_id,
            amount=amount
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("offline_payment.index"))

    # Try to sync immediately if internet is available; otherwise leave the
    # transaction OFFLINE_PENDING_SYNC for later synchronization.
    if backend_reachable():
        try:
            sync.synchronize_transaction(tx)
        except Exception:  # noqa: BLE001
            pass

    flash("Offline payment successful!", "success")

    # A slot booking was started before paying -> confirm the booking and
    # generate its QR pass now that the wallet payment succeeded.
    booking_data = session.get("booking")
    if booking_data:
        booking = _confirm_booking(booking_data, tx.transaction_id)
        if booking is not None:
            session.pop("booking", None)
            session.pop("razorpay_order_id", None)
            return redirect(
                url_for("payment.success", booking_id=booking.id)
            )

    return redirect(
        url_for("offline_payment.receipt", transaction_id=tx.transaction_id)
    )


def _confirm_booking(booking_data, payment_reference):
    """Create the Booking row + QR pass after an offline wallet payment.

    Returns the created Booking, or None when the slot/vehicle no longer
    exists (the offline receipt is then shown instead).
    """
    slot = ParkingSlot.query.get(booking_data.get("slot_id"))
    vehicle = Vehicle.query.get(booking_data.get("vehicle_id"))

    if slot is None or vehicle is None:
        return None

    try:
        entry_datetime = datetime.strptime(
            "{} {}".format(booking_data["entry_date"],
                           booking_data["entry_time"]),
            "%Y-%m-%d %H:%M"
        )
        exit_datetime = datetime.strptime(
            "{} {}".format(booking_data["entry_date"],
                           booking_data["exit_time"]),
            "%Y-%m-%d %H:%M"
        )
    except (KeyError, ValueError):
        return None

    new_booking = Booking(
        user_id=current_user.id,
        slot_id=slot.id,
        vehicle_id=vehicle.id,
        booking_date=entry_datetime.date(),
        entry_time=entry_datetime,
        exit_time=exit_datetime,
        status="Booked",
        parking_fee=booking_data.get("amount"),
        payment_id=payment_reference,
        payment_status="Paid",
        payment_method="Offline Wallet"
    )

    slot.status = "Reserved"

    db.session.add(new_booking)
    db.session.flush()

    try:
        qr_service.create_or_refresh_booking_qr(new_booking)
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()
        return None

    return new_booking


@offline_payment.route("/sync", methods=["POST"])
@login_required
def sync_now():
    """Manually synchronize the user's pending offline transactions."""
    if not backend_reachable():
        flash("No internet connection available. "
              "Transactions will sync automatically when online.", "warning")
        return redirect(url_for("offline_payment.index"))

    result = sync.synchronize_pending(user_id=current_user.id)
    flash(
        "Synchronized {} pending transaction(s) successfully.".format(
            result["synced"]),
        "success"
    )
    return redirect(url_for("offline_payment.index"))


@offline_payment.route("/history")
@login_required
def history():
    transactions = OfflineTransaction.query.filter_by(
        user_id=current_user.id
    ).order_by(OfflineTransaction.id.desc()).all()
    return render_template(
        "offline_payment/history.html",
        transactions=transactions,
        online=backend_reachable()
    )


@offline_payment.route("/receipt/<transaction_id>")
@login_required
def receipt(transaction_id):
    tx = OfflineTransaction.query.filter_by(
        transaction_id=transaction_id).first_or_404()
    wallet = Wallet.query.filter_by(user_id=current_user.id).first()
    receipt_data = op.generate_receipt(tx, wallet)
    return render_template(
        "offline_payment/receipt.html",
        receipt=receipt_data
    )


# ---------------------------------------------------------------------------
# API helpers (used mainly by tests / sync automation)
# ---------------------------------------------------------------------------

@offline_payment.route("/api/balance")
@login_required
def api_balance():
    op.get_or_create_wallet(current_user.id)
    return jsonify({
        "user_id": current_user.id,
        "balance": op.get_wallet_balance(current_user.id)
    })


@offline_payment.route("/api/pending")
@login_required
def api_pending():
    pending = op.pending_transactions(user_id=current_user.id)
    return jsonify({
        "pending": [
            {
                "transaction_id": t.transaction_id,
                "vehicle_number": t.vehicle_number,
                "amount": float(t.amount),
                "status": t.status,
            }
            for t in pending
        ]
    })
