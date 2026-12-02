# SmartPark AI — ESP32 Gate Controller

Firmware for the ESP32 gate node. It connects to the Flask backend over Wi-Fi,
polls the gate-command queue, drives a servo gate, reads four parking-slot
sensors, and optionally authorizes RFID cards.

## What the firmware does

- Connects to Wi-Fi and reconnects automatically if the link drops.
- Checks `GET /api/iot/health` at boot and once per minute.
- Polls `GET /api/iot/gate/command?device_id=esp32-01` every 1.5 seconds.
- On `OPEN_GATE`: opens the servo, beeps, waits 5 seconds, closes the gate,
  then acknowledges with `POST /api/iot/gate/ack`.
- Reads four slot sensors (P1–P4) and posts them to
  `POST /api/iot/sensors` whenever a state changes (and as a 60-second
  heartbeat).
- Optionally reads an RC522 RFID card and calls
  `POST /api/iot/rfid/authorize`. If access is granted, the gate opens.
- Sends every request with the `X-Device-Key` header.
- Provides serial commands for bench testing: `o` open, `c` close,
  `s` post sensors, `p` poll command, `h` health.

## Hardware

| Part | Purpose |
|------|---------|
| ESP32 DevKit (WROOM-32) | Controller |
| SG90 / MG996R servo | Gate arm |
| 4 × IR obstacle sensors (or switches) | Slot occupancy P1–P4 |
| RC522 RFID reader (optional) | RFID entry |
| Active/passive buzzer (optional) | Gate feedback |
| 5 V supply for servo | Do not power the servo from the ESP32 3.3 V pin |

### Default wiring

| Signal | ESP32 GPIO | Notes |
|--------|-----------|-------|
| Servo signal | 13 | Servo VCC to external 5 V, GND common |
| Buzzer | 14 | Optional |
| Status LED | 2 | Onboard LED is usually GPIO 2 |
| IR sensor P1 | 32 | `SENSOR_ACTIVE_LOW = 1` means LOW = occupied |
| IR sensor P2 | 33 | |
| IR sensor P3 | 25 | |
| IR sensor P4 | 26 | |
| RC522 SDA / SS | 5 | 3.3 V only |
| RC522 SCK | 18 | |
| RC522 MOSI | 23 | |
| RC522 MISO | 19 | |
| RC522 RST | 27 | |
| RC522 VCC | 3.3 V | Never use 5 V on RC522 |
| RC522 GND | GND | Common ground with ESP32 and servo supply |

If your sensor outputs HIGH when a car is present, set
`SENSOR_ACTIVE_LOW 0` in `config.h`. If your sensors are simple switches to
ground, keep `SENSOR_USE_PULLUP 1`.

## 1. Install the toolchain

### Arduino IDE

1. Install Arduino IDE 2.x.
2. Add ESP32 board support:
   `File → Preferences → Additional Boards Manager URLs` and add
   `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`
3. In Boards Manager install **esp32 by Espressif Systems**.
4. In Library Manager install:
   - **ESP32Servo** (madhephaestus)
   - **MFRC522** (GithubCommunity / miguelbalboa)
   - **ArduinoJson** (Benoit Blanchon) — version 6.x or 7.x
5. Select **ESP32 Dev Module**, the correct COM port, and upload speed
   921600.

### PlatformIO

```bash
cd esp32
pio run
pio run --target upload
pio device monitor
```

## 2. Create the local configuration

```powershell
Copy-Item esp32\smartpark_gate\config.example.h esp32\smartpark_gate\config.h
```

Edit `esp32/smartpark_gate/config.h`:

| Setting | Value |
|---------|-------|
| `WIFI_SSID` | Your Wi-Fi name (2.4 GHz only) |
| `WIFI_PASSWORD` | Your Wi-Fi password |
| `SERVER_BASE_URL` | `http://<laptop-LAN-IP>:5000` |
| `DEVICE_API_KEY` | Must match `IOT_DEVICE_API_KEY` in the Flask `.env` |
| `DEVICE_ID` | `esp32-01` (must match the QR/gate command device ID) |

Find the laptop IP with:

```powershell
ipconfig
```

Use the IPv4 address of the Wi-Fi adapter, for example
`http://192.168.1.23:5000`. The ESP32 and laptop must be on the same network.

`config.h` is git-ignored so Wi-Fi passwords and device keys are not committed.

## 3. Prepare the backend

From the project root:

```powershell
venv\Scripts\python create_admin.py
venv\Scripts\python init_offline_db.py
venv\Scripts\python app.py
```

The Flask app must listen on all interfaces. `app.py` already uses
`host="0.0.0.0"`.

Allow inbound TCP port 5000 through Windows Firewall:

```powershell
New-NetFirewallRule -DisplayName "SmartPark Flask 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow
```

Verify the device API from the laptop:

```powershell
venv\Scripts\python test_iot_api.py
```

Expected: HTTP 200 and `"message": "SmartPark AI IoT API connected"`.

Make sure the database has parking slots `001`, `002`, `003`, and `004`.
The sensor endpoint maps P1–P4 to those slot numbers.

For RFID, each vehicle must have its card UID saved in `vehicles.rfid_uid`.
The same registered card is used at the same gate for both directions: the
first valid scan enters an active booking and a later scan exits that vehicle.
The backend response indicates whether the operation was `ENTRY` or `EXIT`.
The firmware sends UIDs as uppercase hex separated by spaces, for example
`A1 B2 C3 D4`.

## 4. Upload

1. Connect the ESP32 by USB.
2. Open `esp32/smartpark_gate/smartpark_gate.ino` in Arduino IDE, or run
   `pio run --target upload` from `esp32/`.
3. Open the Serial Monitor at **115200 baud**.
4. Confirm the boot log shows:
   - `[WiFi] Connected, IP: ...`
   - `[Health] OK`
   - `[Sensors] {"slots":...}`
   - `[Gate] ...` when a command arrives

If the serial monitor shows `[WiFi] Connection failed`, the SSID/password or
2.4 GHz band is wrong. If it shows `[Health] Failed: -1` or `-2`, the ESP32
cannot reach the laptop: check `SERVER_BASE_URL`, the firewall, and that both
devices are on the same network.

## 5. End-to-end test

1. Log in to the web app and create a paid booking.
2. Open the booking QR page and scan the QR with the phone, or use the entry
   scan page.
3. A successful QR verification creates a `PENDING` gate command.
4. The ESP32 polls it, the serial monitor prints `[Gate] Command: OPEN_GATE`,
   the servo opens for 5 seconds, and the command is acknowledged.
5. In the database, `gate_commands.status` changes from `PENDING` to `SENT`
   and then `ACKED`.
6. Move a hand in front of an IR sensor and confirm the serial monitor posts
   the new P1–P4 state. The web parking layout should update.

### RFID test

1. Save the card UID in the vehicle record.
2. Keep `GATE_COMMAND_FOR_RFID=false` in `.env` for the direct-open flow.
3. Tap the card. The firmware calls `/api/iot/rfid/authorize`; on success the
   gate opens immediately.
4. If you set `GATE_COMMAND_FOR_RFID=true`, the backend also creates a gate
   command. The firmware handles it and acknowledges the command, so the gate
   does not open twice.
5. For a registered RFID vehicle without a booking, the first scan allocates
   a slot and opens the gate. The next scan returns `PAYMENT_REQUIRED`; open
   the returned payment URL from the web app and pay the existing wallet
   amount. The ESP32 then receives the queued exit command and opens the gate.

## 6. Serial commands

| Key | Action |
|-----|--------|
| `o` | Open the gate locally (no server ack) |
| `c` | Close the gate |
| `s` | Post sensor state immediately |
| `p` | Poll the gate queue immediately |
| `h` | Run a health check |

## 7. Troubleshooting

| Symptom | Fix |
|---------|-----|
| WiFi never connects | Use a 2.4 GHz SSID; ESP32 does not support 5 GHz |
| `HTTP -> -1` | No Wi-Fi connection |
| `HTTP -> -2` | Bad URL; check `SERVER_BASE_URL` and port |
| `HTTP -> 401` | `DEVICE_API_KEY` does not match `.env` |
| `HTTP -> 404` on sensors | Slots `001`–`004` are missing in the database |
| Gate never opens | Check the Serial Monitor for `OPEN_GATE`; test with `o` |
| Servo jitters or resets ESP32 | Power the servo from a separate 5 V supply with common ground |
| RC522 version is `0x00`/`0xFF` | Check 3.3 V power and SPI wiring |
| QR works but no command | Check `gate_commands` table and `device_id` match |
| QR says Access Granted but gate stays closed | Confirm the Serial Monitor shows `[Gate] Command: OPEN_GATE`. If not, check Wi-Fi and `DEVICE_ID`; use the scan page **Retry Gate** button after the device reconnects. |

## 8. Security notes

- Change `IOT_DEVICE_API_KEY` from the test value before a demo.
- Keep `config.h` out of Git; only `config.example.h` is committed.
- This firmware uses plain HTTP because the college prototype runs Flask over
  HTTP. Use HTTPS with a trusted certificate for any real deployment.
- The device key is a shared secret, not a full device identity system.
