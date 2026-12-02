"""Manual IoT API connectivity check.

Run directly:
    python test_iot_api.py

Set these in .env first:
    IOT_BASE_URL=http://<laptop-ip>:5000
    IOT_DEVICE_API_KEY=...
"""

import os

import requests
from dotenv import load_dotenv

load_dotenv()


def main():
    server = os.environ.get("IOT_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    device_key = os.environ.get("IOT_DEVICE_API_KEY", "")

    headers = {"X-Device-Key": device_key}

    print("Testing SmartPark AI connection...")

    try:
        response = requests.get(
            server + "/api/iot/health",
            headers=headers,
            timeout=5,
        )
        print("HTTP Status:", response.status_code)
        print("Response:", response.text)
    except Exception as exc:  # noqa: BLE001
        print("ERROR:", exc)


if __name__ == "__main__":
    main()
