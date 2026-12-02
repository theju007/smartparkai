import uuid
from datetime import datetime

import razorpay

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    session,
    flash,
    request,
    current_app,
    abort,
)

from flask_login import login_required, current_user

from extensions import db
from config import Config

from models.booking import Booking
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from razorpay.errors import SignatureVerificationError
from services import qr_service


payment = Blueprint(
    "payment",
    __name__,
    url_prefix="/payment"
)

client = razorpay.Client(
    auth=(
        Config.RAZORPAY_KEY_ID,
        Config.RAZORPAY_KEY_SECRET
    )
)
def booking_reference():
    return "BK-" + uuid.uuid4().hex[:10].upper()


@payment.route("/test")
def test():
    return "Payment Blueprint Working Successfully!"
@payment.route("/checkout")
@login_required
def checkout():

    booking = session.get("booking")

    if not booking:

        flash(
            "Booking session expired.",
            "warning"
        )

        return redirect(
            url_for("parking.parking_layout")
        )

    amount = int(
        float(
            booking["amount"]
        ) * 100
    )

    # Create a Razorpay order. If the device is offline / Razorpay is
    # unreachable, fall back gracefully: the checkout page still renders
    # and the user can use the Offline Payment (prepaid wallet) section.
    order = None
    order_error = None

    try:

        order = client.order.create({

            "amount": amount,

            "currency": "INR",

            "payment_capture": 1

        })

        session["razorpay_order_id"] = order["id"]

    except Exception as exc:  # noqa: BLE001

        order_error = str(exc)

    return render_template(

        "payment/checkout.html",

        booking=booking,

        order=order,

        order_error=order_error,

        razorpay_key=Config.RAZORPAY_KEY_ID

    )
@payment.route("/verify")
@login_required
def verify():

    booking_data = session.get("booking")

    if not booking_data:
        flash("Booking session expired.", "danger")
        return redirect(url_for("parking.parking_layout"))

    payment_id = request.args.get("payment_id")
    order_id = request.args.get("order_id")
    signature = request.args.get("signature")

    params = {

        "razorpay_order_id": order_id,
        "razorpay_payment_id": payment_id,
        "razorpay_signature": signature

    }

    try:

        client.utility.verify_payment_signature(params)

    except SignatureVerificationError:

        flash(
            "Payment verification failed.",
            "danger"
        )

        return redirect(
            url_for("payment.failure")
        )

    slot = ParkingSlot.query.get(
        booking_data["slot_id"]
    )

    vehicle = Vehicle.query.get(
        booking_data["vehicle_id"]
    )

    if slot is None:

        flash(
            "Parking slot not found.",
            "danger"
        )

        return redirect(
            url_for("parking.parking_layout")
        )

    if vehicle is None:

        flash(
            "Vehicle not found.",
            "danger"
        )

        return redirect(
            url_for("vehicle.my_vehicles")
        )

    entry_datetime = datetime.strptime(

        booking_data["entry_date"] +
        " " +
        booking_data["entry_time"],

        "%Y-%m-%d %H:%M"

    )

    exit_datetime = datetime.strptime(

        booking_data["entry_date"] +
        " " +
        booking_data["exit_time"],

        "%Y-%m-%d %H:%M"

    )

    booking = Booking(

        user_id=current_user.id,

        slot_id=slot.id,

        vehicle_id=vehicle.id,

        booking_date=entry_datetime.date(),

        entry_time=entry_datetime,

        exit_time=exit_datetime,

        status="Booked",

        parking_fee=booking_data["amount"],

        payment_id=payment_id,

        payment_status="Paid",

        payment_method="Razorpay"

    )

    slot.status = "Reserved"

    db.session.add(booking)
    db.session.flush()

    try:
        qr_service.create_or_refresh_booking_qr(booking)
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception(
            "Booking created but QR generation failed"
        )
        flash(
            "Payment succeeded but the QR pass could not be generated. "
            "Please contact the administrator.",
            "danger"
        )
        return redirect(url_for("payment.failure"))

    session.pop("booking", None)

    session.pop("razorpay_order_id", None)

    return redirect(

        url_for(

            "payment.success",

            booking_id=booking.id

        )

    )
@payment.route("/success/<int:booking_id>")
@login_required
def success(booking_id):

    booking = Booking.query.get_or_404(
        booking_id
    )

    if (
        booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        abort(403)

    return render_template(

        "payment/success.html",

        booking=booking

    )


@payment.route("/failure")
@login_required
def failure():

    return render_template(
        "payment/failure.html"
    )


@payment.route("/receipt/<int:booking_id>")
@login_required
def receipt(booking_id):

    booking = Booking.query.get_or_404(
        booking_id
    )

    if (
        booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        abort(403)

    return render_template(

        "payment/receipt.html",

        booking=booking

    )
