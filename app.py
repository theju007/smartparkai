import logging

from flask import Flask

from config import Config
from extensions import db, bcrypt, login_manager, migrate
from routes.vehicle import vehicle

# Import models so SQLAlchemy knows about them
from models.user import User
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from models.booking import Booking
from models.entry_log import EntryLog
from models.exit_log import ExitLog
from models.gate_command import GateCommand
from models.parking_session import ParkingSession
from routes.parking import parking
from routes.booking import booking
from routes.my_bookings import my_bookings
from routes.cancel_booking import cancel_booking
from routes.payment import payment
from routes.admin import admin

# Offline Payment Module
from models.wallet import Wallet
from models.offline_transaction import OfflineTransaction
from models.server_wallet import ServerWallet
from models.server_offline_transaction import ServerOfflineTransaction
from routes.offline_payment import offline_payment
from routes.wallet import wallet
from routes.sync_api import sync_api

# Import blueprint
from routes.auth import auth
from routes.exit import exit_bp
from routes.main import main
from routes.chatbot import chatbot_bp
from routes.api import api
from routes.qr_entry import qr_entry
from routes.rfid import rfid


def create_app():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = Flask(__name__)

    app.config.from_object(Config)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    app.register_blueprint(auth)
    app.register_blueprint(vehicle)
    app.register_blueprint(parking)
    app.register_blueprint(booking)
    app.register_blueprint(my_bookings)
    app.register_blueprint(exit_bp)
    app.register_blueprint(cancel_booking)
    app.register_blueprint(payment)
    app.register_blueprint(admin)
    app.register_blueprint(main)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(qr_entry)

    # Offline Payment Module
    app.register_blueprint(offline_payment)
    app.register_blueprint(wallet)
    app.register_blueprint(sync_api)
    app.register_blueprint(api)
    app.register_blueprint(rfid)

    return app

app = create_app()


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
