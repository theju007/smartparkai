"""Host-side simulator for the ESP32 gate node.

Use this to verify the backend gate queue, sensor endpoint, and device
authentication before flashing real hardware.

Examples:
    python scripts/simulate_esp32.py --sensors
    python scripts/simulate_esp32.py --watch
"""

import argparse
import os
import time

import requests
from dotenv import load_dotenv


def main():
    load_dotenv()

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--server",
        default=os.environ.get("IOT_BASE_URL", "http://127.0.0.1:5000"),
    )
    parser.add_argument(
        "--key",
        default=os.environ.get("IOT_DEVICE_API_KEY", ""),
    )
    parser.add_argument("--device-id", default="esp32-01")
    parser.add_argument("--interval", type=float, default=1.5)
    parser.add_argument("--sensors", action="store_true")
    parser.add_argument("--occupied", default="")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()

    server = args.server.rstrip("/")
    headers = {
        "X-Device-Key": args.key,
        "Content-Type": "application/json",
    }

    occupied = {
        name.strip().upper()
        for name in args.occupied.split(",")
        if name.strip()
    }

    def health():
        response = requests.get(
            server + "/api/iot/health",
            headers=headers,
            timeout=5,
        )
        print("health:", response.status_code, response.text)

    def post_sensors():
        payload = {
            "slots": {
                name: name in occupied
                for name in ("P1", "P2", "P3", "P4")
            }
        }
        response = requests.post(
            server + "/api/iot/sensors",
            json=payload,
            headers=headers,
            timeout=5,
        )
        print("sensors:", response.status_code, response.text)

    def poll_once():
        response = requests.get(
            server + "/api/iot/gate/command",
            params={"device_id": args.device_id},
            headers=headers,
            timeout=5,
        )
        print("poll:", response.status_code, response.text)

        if response.status_code != 200:
            return

        command = response.json().get("command")

        if not command:
            return

        print("command:", command)
        ack = requests.post(
            server + "/api/iot/gate/ack",
            json={"command_id": command["id"], "status": "ACKED"},
            headers=headers,
            timeout=5,
        )
        print("ack:", ack.status_code, ack.text)

    health()

    if args.sensors:
        post_sensors()

    poll_once()

    if not args.watch:
        return

    print("watching for gate commands; press Ctrl+C to stop")

    try:
        while True:
            time.sleep(args.interval)
            poll_once()
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
