"""Wallet routes for the Offline Payment Module.

Provides a local prepaid wallet view and a *simulated* recharge action.

IMPORTANT: This is a college prototype - no real money is involved. The
wallet is topped up with fake/seed amounts for demonstration purposes.
"""
from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from extensions import db
from models.wallet import Wallet
from services import offline_payment as op
from services import sync_service as sync
from utils.connectivity import backend_reachable

wallet = Blueprint("wallet", __name__, url_prefix="/wallet")


@wallet.route("")
@login_required
def view_wallet():
    w = op.get_or_create_wallet(current_user.id)
    pending = op.pending_transactions(user_id=current_user.id)
    return render_template(
        "wallet/view.html",
        wallet=w,
        balance=float(w.balance),
        pending=pending,
        online=backend_reachable()
    )


@wallet.route("/recharge", methods=["POST"])
@login_required
def recharge():
    """Simulated wallet top-up (prototype - not a real bank transaction)."""
    try:
        amount = float(request.form.get("amount", ""))
    except (TypeError, ValueError):
        amount = 0

    if amount <= 0:
        flash("Enter a valid recharge amount.", "danger")
        return redirect(url_for("wallet.view_wallet"))

    w = Wallet.query.filter_by(user_id=current_user.id).first()
    if w is None:
        w = op.get_or_create_wallet(current_user.id)

    w.balance = round(float(w.balance) + amount, 2)
    w.last_updated = datetime.utcnow()
    db.session.commit()

    flash("Wallet recharged successfully (simulated). "
          "New balance Rs. {:.2f}".format(float(w.balance)), "success")
    return redirect(url_for("wallet.view_wallet"))


@wallet.route("/set-balance", methods=["POST"])
@login_required
def set_balance():
    """Developer/test helper: set an exact wallet balance (never negative)."""
    try:
        amount = float(request.form.get("amount", ""))
    except (TypeError, ValueError):
        amount = -1

    if amount < 0:
        flash("Balance cannot be negative.", "danger")
        return redirect(url_for("wallet.view_wallet"))

    w = op.get_or_create_wallet(current_user.id)
    w.balance = round(amount, 2)
    w.last_updated = datetime.utcnow()
    db.session.commit()

    flash("Wallet balance set to Rs. {:.2f}".format(float(w.balance)),
          "success")
    return redirect(url_for("wallet.view_wallet"))
