"""Tests for secure QR entry, duplicate prevention and gate commands.

Run with:
    venv\\Scripts\\python.exe -m pytest tests\\test_qr_entry.py -v

The tests use isolated temporary SQLite databases and never touch MySQL.
"""

import os
import tempfile
from datetime import datetime, timedelta

import pytest

from config import Config

_TMP = tempfile.mkdtemp(prefix="smartpark_qr_test_")
_PRIMARY_DB = os.path.join(_TMP, "primary.db").replace(os.sep, "/")
_OFFLINE_DB = os.path.join(_TMP, "offline.db").replace(os.sep, "/")
_QR_FOLDER = os.path.join(_TMP, "qr_codes")

Config.SQLALCHEMY_DATABASE_URI = "sqlite:///" + _PRIMARY_DB
Config.SQLALCHEMY_BINDS = {"offline": "sqlite:///" + _OFFLINE_DB}
Config.QR_CODE_FOLDER = _QR_FOLDER
Config.PUBLIC_BASE_URL = "http://testserver"
Config.IOT_DEVICE_API_KEY = "test-device-key"
Config.GATE_COMMAND_FOR_RFID = False
Config.GATE_COMMAND_TTL_SECONDS = 30
Config.QR_ENTRY_EARLY_MINUTES = 30

from app import create_app  # noqa: E402
from extensions import bcrypt, db  # noqa: E402
from models.booking import Booking  # noqa: E402
from models.entry_log import EntryLog  # noqa: E402
from models.exit_log import ExitLog  # noqa: E402
from models.gate_command import GateCommand  # noqa: E402
from models.parking_session import ParkingSession  # noqa: E402
from models.parking_slot import ParkingSlot  # noqa: E402
from models.user import User  # noqa: E402
from models.vehicle import Vehicle  # noqa: E402
from models.wallet import Wallet  # noqa: E402
from services import entry_service, qr_service, rfid_service  # noqa: E402


@pytest.fixture(scope="module")
def app():
    test_app = create_app()
    test_app.config.update(TESTING=True)
    with test_app.app_context():
        db.create_all()
    yield test_app
    with test_app.app_context():
        db.session.remove()


@pytest.fixture(autouse=True)
def clean_db(app):
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield
        db.session.remove()


def make_user(email="user@example.com", role="User"):
    user = User(
        name="Test User",
        email=email,
        phone="9999999999",
        password="not-used-in-service-tests",
        role=role,
    )
    db.session.add(user)
    db.session.commit()
    return user


def make_slot(number="001", status="Available"):
    slot = ParkingSlot(
        slot_number=number,
        floor=1,
        slot_type="Car",
        status=status,
    )
    db.session.add(slot)
    db.session.commit()
    return slot


def make_vehicle(user, number="KA-01-AB-1234", rfid_uid="AA BB CC DD"):
    vehicle = Vehicle(
        user_id=user.id,
        vehicle_number=number,
        vehicle_type="Car",
        brand="Test",
        model="Model",
        color="Black",
        rfid_uid=rfid_uid,
    )
    db.session.add(vehicle)
    db.session.commit()
    return vehicle


def make_booking(user, slot, vehicle, entry_offset=-5,
                 exit_offset=60, payment_status="Paid",
                 status="Booked"):
    now = datetime.now()
    booking = Booking(
        user_id=user.id,
        slot_id=slot.id,
        vehicle_id=vehicle.id,
        booking_date=(now + timedelta(minutes=entry_offset)).date(),
        entry_time=now + timedelta(minutes=entry_offset),
        exit_time=now + timedelta(minutes=exit_offset),
        status=status,
        parking_fee=60,
        payment_id="pay_test",
        payment_status=payment_status,
        payment_method="Razorpay",
    )
    db.session.add(booking)
    db.session.commit()
    return booking


def attach_qr(booking):
    raw_token = qr_service.create_or_refresh_booking_qr(booking)
    db.session.commit()
    return raw_token


def test_valid_qr_grants_entry_and_creates_gate_command(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        result = entry_service.authorize_qr(raw_token, user.id)

        assert result["success"] is True
        assert result["access_granted"] is True
        assert result["code"] == "GRANTED"
        assert result["entry_method"] == "QR"
        assert result["gate_command_id"] is not None

        db.session.refresh(booking)
        assert booking.entry_recorded_at is not None
        assert booking.entry_method == "QR"
        assert booking.slot.status == "Occupied"
        assert EntryLog.query.count() == 1
        assert GateCommand.query.count() == 1
        assert GateCommand.query.first().status == "PENDING"


def test_invalid_token_is_denied(app):
    with app.app_context():
        user = make_user()
        result = entry_service.authorize_qr("not-a-real-token", user.id)
        assert result["success"] is True
        assert result["access_granted"] is False
        assert result["code"] == "INVALID_QR"


def test_unauthorized_user_cannot_use_qr(app):
    with app.app_context():
        owner = make_user("owner@example.com")
        other = make_user("other@example.com")
        slot = make_slot()
        vehicle = make_vehicle(owner)
        booking = make_booking(owner, slot, vehicle)
        raw_token = attach_qr(booking)

        result = entry_service.authorize_qr(raw_token, other.id)

        assert result["access_granted"] is False
        assert result["code"] == "ACCESS_DENIED"
        assert EntryLog.query.count() == 0
        assert GateCommand.query.count() == 0


def test_old_token_is_invalid_after_qr_regeneration(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)

        old_token = attach_qr(booking)
        new_token = qr_service.create_or_refresh_booking_qr(booking)
        db.session.commit()

        old_result = entry_service.authorize_qr(old_token, user.id)
        new_result = entry_service.authorize_qr(new_token, user.id)

        assert old_result["access_granted"] is False
        assert old_result["code"] == "INVALID_QR"
        assert new_result["access_granted"] is True
        assert new_result["code"] == "GRANTED"


def test_regenerate_after_entry_is_blocked(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        granted = entry_service.authorize_qr(raw_token, user.id)
        assert granted["access_granted"] is True

        db.session.refresh(booking)
        old_hash = booking.qr_token_hash
        user_id = user.id
        booking_id = booking.id

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True

        response = client.post(
            "/booking/{}/regenerate-qr".format(booking_id)
        )
        assert response.status_code == 302

    with app.app_context():
        booking = db.session.get(Booking, booking_id)
        assert booking.qr_token_hash == old_hash


def test_full_qr_url_is_accepted_as_token(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        qr_url = qr_service.build_entry_url(raw_token)
        result = entry_service.authorize_qr(qr_url, user.id)

        assert result["access_granted"] is True
        assert result["code"] == "GRANTED"


def test_unpaid_booking_is_denied(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(
            user, slot, vehicle, payment_status="Pending"
        )
        raw_token = attach_qr(booking)

        result = entry_service.authorize_qr(raw_token, user.id)

        assert result["access_granted"] is False
        assert result["code"] == "PAYMENT_PENDING"
        assert EntryLog.query.count() == 0


def test_expired_booking_is_denied(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(
            user, slot, vehicle,
            entry_offset=-120,
            exit_offset=-60,
        )
        raw_token = attach_qr(booking)

        result = entry_service.authorize_qr(raw_token, user.id)

        assert result["access_granted"] is False
        assert result["code"] == "EXPIRED"


def test_cancelled_booking_is_denied(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(
            user, slot, vehicle, status="Cancelled"
        )
        raw_token = attach_qr(booking)

        result = entry_service.authorize_qr(raw_token, user.id)

        assert result["access_granted"] is False
        assert result["code"] == "CANCELLED"


def test_second_qr_scan_records_exit(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        first = entry_service.authorize_qr(raw_token, user.id)
        second = entry_service.authorize_qr(raw_token, user.id)

        assert first["access_granted"] is True
        assert second["access_granted"] is True
        assert second["code"] == "EXIT_GRANTED"
        assert second["exit_method"] == "QR"
        assert second["parking_fee"] == 100.0
        assert EntryLog.query.count() == 1
        assert ExitLog.query.count() == 1
        assert GateCommand.query.count() == 2
        db.session.refresh(booking)
        assert booking.status == "Completed"
        assert booking.exit_recorded_at is not None
        assert booking.exit_method == "QR"
        assert booking.slot.status == "Available"


def test_qr_entry_then_rfid_exit(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user, rfid_uid="11 22 33 44")
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        first = entry_service.authorize_qr(raw_token, user.id)
        second = entry_service.authorize_rfid("11 22 33 44")

        assert first["access_granted"] is True
        assert second["access_granted"] is True
        assert second["code"] == "EXIT_GRANTED"
        assert second["exit_method"] == "RFID"
        assert EntryLog.query.count() == 1
        assert ExitLog.query.count() == 1


def test_rfid_entry_then_qr_exit(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user, rfid_uid="55 66 77 88")
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        first = entry_service.authorize_rfid("55 66 77 88")
        second = entry_service.authorize_qr(raw_token, user.id)

        assert first["access_granted"] is True
        assert first["entry_method"] == "RFID"
        assert second["access_granted"] is True
        assert second["code"] == "EXIT_GRANTED"
        assert second["exit_method"] == "QR"
        assert EntryLog.query.count() == 1
        assert ExitLog.query.count() == 1


def test_rfid_exit_uses_actual_entry_time_and_is_idempotent(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user, rfid_uid="66 77 88 99")
        booking = make_booking(user, slot, vehicle)

        entered = entry_service.authorize_rfid("66 77 88 99")
        assert entered["access_granted"] is True

        booking.entry_recorded_at = datetime.now() - timedelta(minutes=90)
        db.session.commit()

        exited = entry_service.authorize_rfid("66 77 88 99")
        repeated = entry_service.authorize_rfid("66 77 88 99")

        assert exited["code"] == "EXIT_GRANTED"
        assert 90 <= exited["duration_minutes"] <= 91
        assert exited["parking_fee"] == 200.0
        assert repeated["access_granted"] is False
        assert repeated["code"] == "EXIT_ALREADY_COMPLETED"
        assert ExitLog.query.count() == 1


def test_registered_rfid_enters_without_booking(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user, rfid_uid="AA BB CC DD")

        result = entry_service.authorize_rfid("AA BB CC DD")

        assert result["access_granted"] is True
        assert result["code"] == "RFID_ENTRY_GRANTED"
        assert result.get("booking_id") is None
        assert result["session_id"] is not None

        parking_session = db.session.get(
            ParkingSession, result["session_id"]
        )
        assert parking_session.status == "ACTIVE"
        assert parking_session.vehicle_id == vehicle.id
        assert parking_session.slot_id == slot.id
        assert slot.status == "Occupied"
        assert EntryLog.query.filter_by(
            session_id=parking_session.id
        ).count() == 1


def test_rfid_walkin_exit_requires_payment_then_opens_gate(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user, rfid_uid="10 20 30 40")
        db.session.add(Wallet(user_id=user.id, balance=500))
        db.session.commit()

        entered = entry_service.authorize_rfid("10 20 30 40")
        parking_session = db.session.get(
            ParkingSession, entered["session_id"]
        )
        parking_session.entry_time = datetime.now() - timedelta(minutes=90)
        db.session.commit()

        payment_required = entry_service.authorize_rfid("10 20 30 40")

        assert payment_required["access_granted"] is False
        assert payment_required["code"] == "PAYMENT_REQUIRED"
        assert payment_required["parking_fee"] == 200.0
        assert GateCommand.query.count() == 0
        assert slot.status == "Occupied"

        with app.test_client() as client:
            with client.session_transaction() as flask_session:
                flask_session["_user_id"] = str(user.id)
                flask_session["_fresh"] = True

            payment_page = client.get(
                "/rfid/session/{}/pay".format(parking_session.id)
            )
            assert payment_page.status_code == 200
            assert b"Pay and Open Exit Gate" in payment_page.data

        payment = rfid_service.pay_and_complete_exit(
            parking_session,
            user.id,
        )

        assert payment["success"] is True
        db.session.refresh(parking_session)
        db.session.refresh(slot)
        assert parking_session.status == "COMPLETED"
        assert parking_session.payment_status == "PAID"
        assert slot.status == "Available"
        assert GateCommand.query.count() == 1
        assert ExitLog.query.filter_by(
            session_id=parking_session.id
        ).count() == 1


def test_only_token_hash_is_stored(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        db.session.refresh(booking)

        assert booking.qr_token_hash != raw_token
        assert booking.qr_token_hash == qr_service.hash_token(raw_token)
        assert len(booking.qr_token_hash) == 64


def test_qr_payload_has_no_personal_data(app):
    with app.app_context():
        url = qr_service.build_entry_url("sample-token")
        assert "sample-token" in url
        assert "Test User" not in url
        assert "KA-01-AB-1234" not in url
        assert "pay_test" not in url


def test_entry_and_gate_api_flow(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)
        user_id = user.id

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True

        response = client.post(
            "/api/entry/verify",
            json={"token": raw_token},
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data["access_granted"] is True

        headers = {"X-Device-Key": "test-device-key"}

        poll = client.get(
            "/api/iot/gate/command?device_id=esp32-01",
            headers=headers,
        )
        assert poll.status_code == 200
        command = poll.get_json()["command"]
        assert command is not None
        assert command["command"] == "OPEN_GATE"

        ack = client.post(
            "/api/iot/gate/ack",
            json={"command_id": command["id"], "status": "ACKED"},
            headers=headers,
        )
        assert ack.status_code == 200
        assert ack.get_json()["status"] == "ACKED"

        with app.app_context():
            assert db.session.get(
                GateCommand, command["id"]
            ).status == "ACKED"


def test_login_preserves_qr_next_url(app):
    with app.app_context():
        user = User(
            name="Login User",
            email="login@example.com",
            phone="9999999999",
            password=bcrypt.generate_password_hash("secret").decode(),
            role="User",
        )
        db.session.add(user)
        db.session.commit()

    client = app.test_client()
    response = client.post(
        "/login",
        data={
            "email": "login@example.com",
            "password": "secret",
            "next": "/entry/scan?token=abc",
        },
    )

    assert response.status_code == 302
    assert "/entry/scan?token=abc" in response.headers["Location"]


def test_scan_secure_link_preserves_token(app):
    with app.app_context():
        user = make_user("scanner@example.com")
        user_id = user.id

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True

        response = client.get("/entry/scan?token=abc")

        assert response.status_code == 200
        assert (
            b"https://localhost:5443/entry/scan?token=abc"
            in response.data
        )


def test_gate_retry_queues_new_command_after_expiry(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)

        first = entry_service.authorize_qr(raw_token, user.id)
        assert first["gate_command_id"] is not None

        first_command = db.session.get(
            GateCommand, first["gate_command_id"]
        )
        first_command.status = "EXPIRED"
        first_command.expires_at = datetime.now() - timedelta(minutes=1)
        db.session.commit()

        second = entry_service.queue_gate_open(booking.id)

        assert second["success"] is True
        assert second["access_granted"] is True
        assert second["code"] == "GATE_QUEUED"
        assert second["gate_command_id"] != first["gate_command_id"]
        assert GateCommand.query.count() == 2


def test_gate_retry_endpoint_and_status_api(app):
    with app.app_context():
        user = make_user()
        slot = make_slot()
        vehicle = make_vehicle(user)
        booking = make_booking(user, slot, vehicle)
        raw_token = attach_qr(booking)
        granted = entry_service.authorize_qr(raw_token, user.id)
        command_id = granted["gate_command_id"]
        booking_id = booking.id
        user_id = user.id

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True

        status_response = client.get(
            "/api/entry/gate/status/{}".format(command_id)
        )
        assert status_response.status_code == 200
        assert status_response.get_json()["status"] == "PENDING"

        retry_response = client.post(
            "/api/entry/gate/open",
            json={"booking_id": booking_id},
        )
        assert retry_response.status_code == 200
        retry_data = retry_response.get_json()
        assert retry_data["code"] == "GATE_ALREADY_QUEUED"
        assert retry_data["gate_command_id"] == command_id

        headers = {"X-Device-Key": "test-device-key"}

        poll = client.get(
            "/api/iot/gate/command?device_id=esp32-01",
            headers=headers,
        )
        command = poll.get_json()["command"]
        assert command["id"] == command_id

        ack = client.post(
            "/api/iot/gate/ack",
            json={"command_id": command_id, "status": "ACKED"},
            headers=headers,
        )
        assert ack.status_code == 200

        status_response = client.get(
            "/api/entry/gate/status/{}".format(command_id)
        )
        assert status_response.get_json()["status"] == "ACKED"
