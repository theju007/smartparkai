import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


class Config:
    IOT_DEVICE_API_KEY = os.environ.get("IOT_DEVICE_API_KEY", "")

    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

    GEMINI_ENABLED = bool(GEMINI_API_KEY)

    GEMINI_TIMEOUT_MS = int(
        os.environ.get("GEMINI_TIMEOUT_MS", "10000")
    )

    CHATBOT_RATE_LIMIT = int(
        os.environ.get("CHATBOT_RATE_LIMIT", "20")
    )

    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "smartpark-secret-key-change-me"
    )

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://root:1234@localhost/smart_parking?charset=utf8mb4"
    )

    # Additional SQLAlchemy bind used by the offline module.
    # - "offline" : local SQLite database storing the wallet + pending offline
    #   transactions. This remains fully functional with no internet access.
    # - All other models continue to use the primary MySQL database.
    _INSTANCE_DIR = os.path.join(
        os.path.abspath(os.path.dirname(__file__)), "instance")

    try:
        os.makedirs(_INSTANCE_DIR, exist_ok=True)
    except OSError:
        pass

    SQLALCHEMY_BINDS = {
        "offline": "sqlite:///" + os.path.join(_INSTANCE_DIR,
                                               "offline_wallet.db")
    }

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "")

    RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "")

    # Public URL used inside generated QR codes. For a phone demo this must
    # be the laptop's LAN address, e.g. https://10.105.135.173:5000
    PUBLIC_BASE_URL = os.environ.get(
        "PUBLIC_BASE_URL",
        "http://127.0.0.1:5000"
    ).rstrip("/")

    # Separate local HTTPS port used by phone camera scanning.
    HTTPS_PORT = int(os.environ.get("HTTPS_PORT", "5443"))

    # QR entry is allowed this many minutes before the booking entry time.
    QR_ENTRY_EARLY_MINUTES = int(
        os.environ.get("QR_ENTRY_EARLY_MINUTES", "30")
    )

    # Default gate controller ID used when queueing commands.
    IOT_DEFAULT_DEVICE_ID = os.environ.get(
        "IOT_DEFAULT_DEVICE_ID", "esp32-01"
    )

    # How long an ESP32 gate command remains valid.
    GATE_COMMAND_TTL_SECONDS = int(
        os.environ.get("GATE_COMMAND_TTL_SECONDS", "120")
    )

    # A gate re-open can be requested for this many seconds after entry.
    GATE_RETRY_WINDOW_SECONDS = int(
        os.environ.get("GATE_RETRY_WINDOW_SECONDS", "900")
    )

    # Keep False until the ESP32 firmware polls the gate command queue.
    # RFID keeps using the direct access_granted response in Phase 1.
    GATE_COMMAND_FOR_RFID = os.environ.get(
        "GATE_COMMAND_FOR_RFID", "false"
    ).lower() in ("1", "true", "yes", "on")

    RFID_REENTRY_COOLDOWN_SECONDS = int(
        os.environ.get("RFID_REENTRY_COOLDOWN_SECONDS", "30")
    )

    # Folder used to store generated QR images.
    QR_CODE_FOLDER = os.environ.get(
        "QR_CODE_FOLDER",
        os.path.join(
            os.path.abspath(os.path.dirname(__file__)),
            "static",
            "qr_codes"
        )
    )
