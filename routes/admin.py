from flask import Blueprint, render_template
from flask_login import login_required, current_user

from models.user import User
from models.vehicle import Vehicle
from models.booking import Booking
from models.parking_slot import ParkingSlot
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    send_file,
)

from extensions import db
from sqlalchemy import or_
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from datetime import date, datetime

from services import analytics_service, report_service




admin = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin"
)


from sqlalchemy import func
from datetime import date

@admin.route("/dashboard")
@login_required
def dashboard():

    if current_user.role != "Admin":
        return "Access Denied", 403

    total_users = User.query.count()
    total_vehicles = Vehicle.query.count()
    total_bookings = Booking.query.count()

    available_slots = ParkingSlot.query.filter_by(status="Available").count()
    reserved_slots = ParkingSlot.query.filter_by(status="Reserved").count()
    occupied_slots = ParkingSlot.query.filter_by(status="Occupied").count()

    total_revenue = (
        db.session.query(func.sum(Booking.parking_fee))
        .filter(Booking.payment_status == "Paid")
        .scalar()
    ) or 0

    today = date.today()

    today_bookings = Booking.query.filter(
        Booking.booking_date == today
    ).count()

    today_revenue = (
        db.session.query(func.sum(Booking.parking_fee))
        .filter(
            Booking.payment_status == "Paid",
            func.date(Booking.created_at) == today
        )
        .scalar()
    ) or 0

    analytics = analytics_service.build_dashboard_analytics()

    return render_template(
        "admin/dashboard.html",

        total_users=total_users,
        total_vehicles=total_vehicles,
        total_bookings=total_bookings,

        available_slots=available_slots,
        reserved_slots=reserved_slots,
        occupied_slots=occupied_slots,

        total_revenue=total_revenue,
        today_bookings=today_bookings,
        today_revenue=today_revenue,
        analytics=analytics,
    )
@admin.route("/users")
@login_required
def users():

    if current_user.role != "Admin":
        return "Access Denied", 403

    search = request.args.get("search", "").strip()

    query = User.query

    if search:

        query = query.filter(

            or_(

                User.name.ilike(f"%{search}%"),

                User.email.ilike(f"%{search}%")

            )

        )

    users = query.order_by(User.id).all()

    return render_template(

        "admin/users.html",

        users=users,

        search=search

    )
@admin.route("/users/toggle-role/<int:id>")
@login_required
def toggle_role(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    user = User.query.get_or_404(id)

    if user.id == current_user.id:

        flash(
            "You cannot change your own role.",
            "warning"
        )

        return redirect(url_for("admin.users"))

    if user.role == "User":

        user.role = "Admin"

    else:

        user.role = "User"

    db.session.commit()

    flash(
        "User role updated successfully.",
        "success"
    )

    return redirect(url_for("admin.users"))
@admin.route("/users/delete/<int:id>")
@login_required
def delete_user(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    user = User.query.get_or_404(id)

    if user.id == current_user.id:

        flash(
            "You cannot delete your own account.",
            "danger"
        )

        return redirect(url_for("admin.users"))

    active_booking = Booking.query.filter(

        Booking.user_id == user.id,

        Booking.status.in_(["Booked", "Reserved"])

    ).first()

    if active_booking:

        flash(
            "User has active bookings and cannot be deleted.",
            "warning"
        )

        return redirect(url_for("admin.users"))

    db.session.delete(user)

    db.session.commit()

    flash(
        "User deleted successfully.",
        "success"
    )

    return redirect(url_for("admin.users"))



@admin.route("/slots")
@login_required
def slots():

    if current_user.role != "Admin":
        return "Access Denied", 403

    slots = ParkingSlot.query.order_by(
        ParkingSlot.slot_number
    ).all()

    return render_template(
        "admin/parking_slots.html",
        slots=slots
    )
@admin.route("/slots/add", methods=["GET", "POST"])
@login_required
def add_slot():

    if current_user.role != "Admin":
        return "Access Denied", 403

    if request.method == "POST":

        slot = ParkingSlot(

            slot_number=request.form["slot_number"],

            floor=request.form["floor"],

            slot_type=request.form["slot_type"],

            status=request.form["status"]

        )

        db.session.add(slot)

        db.session.commit()

        flash(
            "Parking Slot Added Successfully!",
            "success"
        )

        return redirect(
            url_for("admin.slots")
        )

    return render_template(
        "admin/add_slot.html"
    )
@admin.route("/slots/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_slot(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    slot = ParkingSlot.query.get_or_404(id)

    if request.method == "POST":

        duplicate = ParkingSlot.query.filter(
            ParkingSlot.slot_number == request.form["slot_number"],
            ParkingSlot.id != id
        ).first()

        if duplicate:
            flash("Slot Number already exists.", "danger")
            return redirect(request.url)

        slot.slot_number = request.form["slot_number"]
        slot.floor = request.form["floor"]
        slot.slot_type = request.form["slot_type"]
        slot.status = request.form["status"]

        db.session.commit()

        flash("Parking Slot Updated Successfully!", "success")

        return redirect(url_for("admin.slots"))

    return render_template(
        "admin/edit_slot.html",
        slot=slot
    )
@admin.route("/slots/delete/<int:id>")
@login_required
def delete_slot(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    slot = ParkingSlot.query.get_or_404(id)

    if slot.status == "Occupied":

        flash(
            "Occupied slot cannot be deleted.",
            "warning"
        )

        return redirect(url_for("admin.slots"))

    db.session.delete(slot)

    db.session.commit()

    flash(
        "Parking Slot Deleted Successfully!",
        "success"
    )

    return redirect(url_for("admin.slots"))


@admin.route("/vehicles")
@login_required
def vehicles():

    if current_user.role != "Admin":
        return "Access Denied", 403

    search = request.args.get("search", "").strip()

    query = Vehicle.query.join(User)

    if search:
        query = query.filter(
            or_(
                Vehicle.vehicle_number.ilike(f"%{search}%"),
                Vehicle.vehicle_type.ilike(f"%{search}%"),
                Vehicle.brand.ilike(f"%{search}%"),
                Vehicle.model.ilike(f"%{search}%"),
                Vehicle.rfid_uid.ilike(f"%{search}%"),
                User.name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%"),
            )
        )

    vehicles = query.order_by(Vehicle.id.desc()).all()

    return render_template(
        "admin/vehicles.html",
        vehicles=vehicles,
        search=search,
    )


@admin.route("/vehicles/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_vehicle(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    vehicle = Vehicle.query.get_or_404(id)

    if request.method == "POST":
        vehicle_number = request.form.get(
            "vehicle_number", ""
        ).strip().upper()
        vehicle_type = request.form.get("vehicle_type", "").strip()
        brand = request.form.get("brand", "").strip()
        model = request.form.get("model", "").strip()
        color = request.form.get("color", "").strip()
        rfid_uid = request.form.get("rfid_uid", "").strip().upper() or None
        rfid_status = request.form.get("rfid_status", "ACTIVE").upper()

        if rfid_status not in ("ACTIVE", "BLOCKED"):
            rfid_status = "ACTIVE"

        if not all(
            [vehicle_number, vehicle_type, brand, model, color]
        ):
            flash("All vehicle fields except RFID are required.", "danger")
            return redirect(url_for("admin.edit_vehicle", id=id))

        duplicate = Vehicle.query.filter(
            Vehicle.vehicle_number == vehicle_number,
            Vehicle.id != id,
        ).first()

        if duplicate:
            flash(
                "Vehicle number already belongs to another vehicle.",
                "danger",
            )
            return redirect(url_for("admin.edit_vehicle", id=id))

        if rfid_uid:
            duplicate_rfid = Vehicle.query.filter(
                Vehicle.rfid_uid == rfid_uid,
                Vehicle.id != id,
            ).first()
            if duplicate_rfid:
                flash(
                    "RFID UID already belongs to another vehicle.",
                    "danger",
                )
                return redirect(url_for("admin.edit_vehicle", id=id))

        vehicle.vehicle_number = vehicle_number
        vehicle.vehicle_type = vehicle_type
        vehicle.brand = brand
        vehicle.model = model
        vehicle.color = color
        vehicle.rfid_uid = rfid_uid
        vehicle.rfid_status = rfid_status

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(
                "Vehicle number already exists. Please use a different "
                "number.",
                "danger",
            )
            return redirect(url_for("admin.edit_vehicle", id=id))

        flash("Vehicle updated successfully.", "success")
        return redirect(url_for("admin.vehicles"))

    return render_template(
        "admin/edit_vehicle.html",
        vehicle=vehicle,
    )


@admin.route("/vehicles/delete/<int:id>")
@login_required
def delete_vehicle(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    vehicle = Vehicle.query.get_or_404(id)

    if Booking.query.filter_by(vehicle_id=vehicle.id).first():
        flash(
            "This vehicle has booking history and cannot be deleted.",
            "warning",
        )
        return redirect(url_for("admin.vehicles"))

    db.session.delete(vehicle)
    db.session.commit()

    flash("Vehicle deleted successfully.", "success")
    return redirect(url_for("admin.vehicles"))


@admin.route("/bookings")
@login_required
def bookings():

    if current_user.role != "Admin":
        return "Access Denied", 403

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    query = Booking.query

    if search:

        query = query.join(User).join(ParkingSlot).filter(

            or_(

                User.name.ilike(f"%{search}%"),

                User.email.ilike(f"%{search}%"),

                ParkingSlot.slot_number.ilike(f"%{search}%")

            )

        )

    if status:

        query = query.filter(
            Booking.status == status
        )

    bookings = query.order_by(
        Booking.id.desc()
    ).all()

    return render_template(

        "admin/bookings.html",

        bookings=bookings,

        search=search,

        status=status

    )
@admin.route("/bookings/cancel/<int:id>")
@login_required
def cancel_booking(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    booking = Booking.query.get_or_404(id)

    booking.status = "Cancelled"

    booking.slot.status = "Available"

    db.session.commit()

    flash(
        "Booking cancelled successfully.",
        "success"
    )

    return redirect(url_for("admin.bookings"))
@admin.route("/bookings/complete/<int:id>")
@login_required
def complete_booking(id):

    if current_user.role != "Admin":
        return "Access Denied", 403

    booking = Booking.query.get_or_404(id)

    booking.status = "Completed"

    booking.slot.status = "Available"

    db.session.commit()

    flash(
        "Booking completed successfully.",
        "success"
    )

    return redirect(url_for("admin.bookings"))









@admin.route("/payments")
@login_required
def payments():

    if current_user.role != "Admin":
        return "Access Denied", 403

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    query = Booking.query.join(User)

    if search:
        query = query.filter(
            or_(
                User.name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%"),
                Booking.payment_id.ilike(f"%{search}%")
            )
        )

    if status:
        query = query.filter(
            Booking.payment_status == status
        )

    payments = query.order_by(
        Booking.id.desc()
    ).all()

    total_revenue = (
        db.session.query(func.sum(Booking.parking_fee))
        .filter(
            Booking.payment_status == "Paid"
        )
        .scalar()
    ) or 0

    today = date.today()

    today_revenue = (
        db.session.query(func.sum(Booking.parking_fee))
        .filter(
            Booking.payment_status == "Paid",
            func.date(Booking.created_at) == today
        )
        .scalar()
    ) or 0

    return render_template(
        "admin/payments.html",
        payments=payments,
        total_revenue=total_revenue,
        today_revenue=today_revenue,
        search=search,
        status=status
    )


@admin.route("/reports/export/excel")
@login_required
def export_excel_report():

    if current_user.role != "Admin":
        return "Access Denied", 403

    stream = report_service.build_excel_report()
    filename = "smartpark_report_{}.xlsx".format(
        datetime.now().strftime("%Y%m%d_%H%M%S")
    )

    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )


@admin.route("/reports/export/pdf")
@login_required
def export_pdf_report():

    if current_user.role != "Admin":
        return "Access Denied", 403

    stream = report_service.build_pdf_report()
    filename = "smartpark_report_{}.pdf".format(
        datetime.now().strftime("%Y%m%d_%H%M%S")
    )

    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf",
    )
