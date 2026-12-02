from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from flask_login import login_required, current_user

from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from datetime import datetime

booking = Blueprint("booking", __name__)


@booking.route("/book/<int:slot_id>", methods=["GET", "POST"])
@login_required
def book_slot(slot_id):

    slot = ParkingSlot.query.get_or_404(slot_id)

    # Prevent booking unavailable slots
    if slot.status != "Available":
        flash("This parking slot is no longer available.", "danger")
        return redirect(url_for("parking.parking_layout"))

    vehicles = Vehicle.query.filter_by(
        user_id=current_user.id
    ).all()

    if request.method == "POST":

        entry_datetime = datetime.strptime(
            request.form["entry_date"] + " " + request.form["entry_time"],
            "%Y-%m-%d %H:%M"
        )

        exit_datetime = datetime.strptime(
            request.form["entry_date"] + " " + request.form["exit_time"],
            "%Y-%m-%d %H:%M"
        )

    # Prevent invalid booking
        if exit_datetime <= entry_datetime:
            flash("Exit time must be after entry time.", "danger")
            return redirect(request.url)

    # Calculate duration in hours
        hours = (exit_datetime - entry_datetime).total_seconds() / 3600

    # Parking charge
        rate_per_hour = 100
        amount = max(100, round(hours * rate_per_hour))

        session["booking"] = {

            "slot_id": slot.id,

            "slot_number": slot.slot_number,

            "vehicle_id": int(request.form["vehicle_id"]),

            "entry_date": request.form["entry_date"],

            "entry_time": request.form["entry_time"],

            "exit_time": request.form["exit_time"],

            "amount": amount

        }

        return redirect(
            url_for("payment.checkout")
        )

    return render_template(
        "user/booking.html",
        slot=slot,
        vehicles=vehicles
    )