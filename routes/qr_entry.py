"""Phone QR entry page and verification API."""

import os
import time
from collections import defaultdict, deque
from datetime import datetime
from urllib.parse import urlsplit

from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
    flash,
)
from flask_login import current_user, login_required

from extensions import db
from models.booking import Booking
from models.gate_command import GateCommand
from services import entry_service, qr_service


qr_entry = Blueprint("qr_entry", __name__)

_request_log = defaultdict(deque)
MAX_VERIFY_PER_MINUTE = 20


def _secure_scan_url(token=""):
    """Build the HTTPS scanner URL for the host the user is visiting."""
    host = urlsplit("//{}".format(request.host or "127.0.0.1")).hostname
    host = host or "127.0.0.1"
    if ":" in host and not host.startswith("["):
        host = "[{}]".format(host)

    https_port = current_app.config.get("HTTPS_PORT", 5443)
    netloc = host
    if https_port != 443:
        netloc = "{}:{}".format(host, https_port)

    path = url_for("qr_entry.scan", token=token) if token else url_for(
        "qr_entry.scan"
    )
    return "https://{}{}".format(netloc, path)


def _rate_allowed(ip):
    now = time.time()
    log = _request_log[ip]

    while log and now - log[0] > 60:
        log.popleft()

    if len(log) >= MAX_VERIFY_PER_MINUTE:
        return False

    log.append(now)
    return True


@qr_entry.route("/entry/scan")
@login_required
def scan():
    https_scan_url = _secure_scan_url(request.args.get("token", ""))

    return render_template(
        "entry/scan.html",
        initial_token=request.args.get("token", ""),
        https_scan_url=https_scan_url,
    )


@qr_entry.route("/api/entry/verify", methods=["POST"])
@login_required
def verify_api():
    ip = request.remote_addr or "unknown"

    if not _rate_allowed(ip):
        return jsonify({
            "success": False,
            "access_granted": False,
            "code": "RATE_LIMITED",
            "message": "Too many scans. Please wait a moment.",
        }), 429

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "access_granted": False,
            "code": "INVALID_REQUEST",
            "message": "Invalid request",
        }), 400

    token = data.get("token")

    if not isinstance(token, str) or not token.strip():
        return jsonify({
            "success": False,
            "access_granted": False,
            "code": "INVALID_TOKEN",
            "message": "Invalid QR: Access Denied",
        }), 400

    result = entry_service.authorize_qr(
        token,
        current_user.id,
        is_admin=(current_user.role == "Admin"),
        device_id=current_app.config.get(
            "IOT_DEFAULT_DEVICE_ID", "esp32-01"
        ),
    )

    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code


@qr_entry.route("/api/entry/gate/open", methods=["POST"])
@login_required
def open_gate_api():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid request",
        }), 400

    booking_id = data.get("booking_id")

    try:
        booking_id = int(booking_id)
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Invalid booking",
        }), 400

    booking = db.session.get(Booking, booking_id)

    if booking is None:
        return jsonify({
            "success": False,
            "message": "Booking not found",
        }), 404

    if (
        booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        return jsonify({
            "success": False,
            "message": "Access denied",
        }), 403

    result = entry_service.queue_gate_open(
        booking.id,
        device_id=current_app.config.get(
            "IOT_DEFAULT_DEVICE_ID", "esp32-01"
        ),
    )

    return jsonify(result), (200 if result.get("success") else 400)


@qr_entry.route("/api/entry/gate/status/<int:command_id>")
@login_required
def gate_status_api(command_id):
    command = db.session.get(GateCommand, command_id)

    if command is None:
        return jsonify({
            "success": False,
            "message": "Gate command not found",
        }), 404

    booking = command.booking

    if (
        booking is not None
        and booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        return jsonify({
            "success": False,
            "message": "Access denied",
        }), 403

    if (
        command.status in ("PENDING", "SENT")
        and command.expires_at is not None
        and command.expires_at <= datetime.now()
    ):
        command.status = "EXPIRED"
        db.session.commit()

    return jsonify({
        "success": True,
        "command_id": command.id,
        "booking_id": command.booking_id,
        "status": command.status,
        "created_at": (
            command.created_at.isoformat()
            if command.created_at else None
        ),
        "delivered_at": (
            command.delivered_at.isoformat()
            if command.delivered_at else None
        ),
        "acked_at": (
            command.acked_at.isoformat()
            if command.acked_at else None
        ),
        "expires_at": (
            command.expires_at.isoformat()
            if command.expires_at else None
        ),
    })


@qr_entry.route("/booking/<int:booking_id>/qr")
@login_required
def booking_qr(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if (
        booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        abort(403)

    if not booking.qr_filename:
        abort(404)

    folder = current_app.config.get("QR_CODE_FOLDER") or os.path.join(
        current_app.root_path,
        "static",
        "qr_codes",
    )

    response = send_from_directory(
        folder,
        booking.qr_filename,
        mimetype="image/png",
        max_age=0,
    )

    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, max-age=0"
    )
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


@qr_entry.route(
    "/booking/<int:booking_id>/regenerate-qr",
    methods=["POST"]
)
@login_required
def regenerate_qr(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if (
        booking.user_id != current_user.id
        and current_user.role != "Admin"
    ):
        abort(403)

    if (
        booking.status != "Booked"
        or booking.payment_status != "Paid"
    ):
        flash(
            "Only active paid bookings can have a QR pass generated.",
            "warning",
        )
        return redirect(url_for("my_bookings.my_bookings_page"))

    if booking.entry_recorded_at is not None:
        flash(
            "Entry is already recorded for this booking, so a new QR pass "
            "cannot be generated.",
            "warning",
        )
        return redirect(url_for("my_bookings.my_bookings_page"))

    raw_token = qr_service.create_or_refresh_booking_qr(booking)
    db.session.commit()

    flash("A new single-use QR pass was generated.", "success")

    return render_template(
        "entry/qr_code.html",
        booking=booking,
        raw_token=raw_token,
    )
