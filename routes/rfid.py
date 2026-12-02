from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models.parking_session import ParkingSession
from services import rfid_service
from services import offline_payment as payment_service


rfid = Blueprint("rfid", __name__, url_prefix="/rfid")


@rfid.route("/sessions")
@login_required
def sessions():
    parking_sessions = (
        ParkingSession.query
        .filter(ParkingSession.vehicle.has(user_id=current_user.id))
        .order_by(ParkingSession.entry_time.desc())
        .limit(25)
        .all()
    )
    return render_template(
        "rfid/sessions.html",
        parking_sessions=parking_sessions,
    )


@rfid.route("/session/<int:session_id>/pay", methods=["GET", "POST"])
@login_required
def exit_payment(session_id):
    parking_session = ParkingSession.query.get_or_404(session_id)

    if (
        not parking_session.vehicle
        or parking_session.vehicle.user_id != current_user.id
    ):
        return "Access Denied", 403

    if request.method == "POST":
        result = rfid_service.pay_and_complete_exit(
            parking_session,
            current_user.id,
        )
        flash(
            result["message"],
            "success" if result.get("success") else "danger",
        )
        if result.get("success"):
            return redirect(url_for("rfid.exit_payment", session_id=session_id))

    balance = payment_service.get_wallet_balance(current_user.id)
    return render_template(
        "rfid/exit_payment.html",
        parking_session=parking_session,
        balance=balance,
    )
