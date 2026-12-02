from flask import Blueprint, abort, redirect, url_for, flash
from flask_login import current_user, login_required

from models.booking import Booking
from services.exit_service import complete_booking_exit

exit_bp = Blueprint("exit", __name__)


@exit_bp.route("/exit/<int:booking_id>")
@login_required
def vehicle_exit(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if (
        booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        abort(403)

    result = complete_booking_exit(
        booking,
        "MANUAL",
        user_id=current_user.id,
        is_admin=(current_user.role == "Admin"),
        create_gate_command=False,
    )

    flash(
        result.get("message", "Vehicle exit failed"),
        "success" if result.get("access_granted") else "danger",
    )

    return redirect(
        url_for("my_bookings.my_bookings_page")
    )
