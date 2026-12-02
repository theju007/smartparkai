# SmartPark AI — Offline Payment Module

SmartPark AI is an IoT-based smart vehicle parking management system. This
project adds a complete **Offline Payment Module**: a prepaid-wallet payment
system that lets a user pay their parking fee even there is no internet
connection. This is a **college prototype** — no real-money banking is
involved; the wallet is simulated.

---

## 1. Features

- **Offline prepaid wallet** stored on the device (local SQLite).
- **Parking fee calculation** that reuses SmartPark AI's existing fee logic:
  ₹100 per hour with a ₹100 minimum charge.
- **Offline Payment** that works with no internet and records the
  transaction locally.
- **Automatic synchronization** of pending transactions to the server
  database when internet connectivity returns.
- **Duplicate transaction prevention** (unique transaction ID + idempotent
  sync).
- **Payment receipt** generation/printing.
- **Clear payment statuses**: `PAYMENT_SUCCESS`, `OFFLINE_PENDING_SYNC`,
  `SYNCED`, `PAYMENT_FAILED`.
- **Insuffient Wallet Balance** handling (payment never completes).

Existing Razorpay online payments, booking, parking, vehicle, admin, and
authentication features are **preserved** and work as before.

---

## 2. Architecture

```
User
  ↓
SmartPark AI
  ↓
Parking Fee Calculation
  ↓
Offline Payment Module
  ↓
Local Wallet                 (SQLite: instance/offline_wallet.db)
  ↓
Local Database (SQLite)      (offline_transactions)
  ↓
Offline Transaction          (status OFFLINE_PENDING_SYNC)
  ↓
Internet Available?
  ↓
Backend Synchronization      (/api/offline/sync)
  ↓
Server Database             (MySQL: server_wallets, server_offline_transactions)
```

Two databases are used via Flask-SQLAlchemy **binds**:

| Data | Storage |
|------|---------|
| Existing SmartPark AI data (users, bookings, vehicles, slots …) | MySQL (`smart_parking`) |
| Offline wallet + pending offline transactions | Local SQLite (`instance/offline_wallet.db`) |
| Server-side copies of wallets + synced offline transactions | MySQL (`server_wallets`, `server_offline_transactions`) |

The offline module never requires the MySQL server or the internet to record
a wallet payment — it writes to the local SQLite database.

---

## 3. Offline Payment Workflow

1. User enters the parking area.
2. The existing SmartPark AI system identifies the vehicle/user and assigns a
   parking slot (booking flow).
3. The system records entry time.
4. On exit, the parking fee is calculated from the booking duration.
5. The check-out / payment screen displays:
   - Vehicle number
   - Parking duration
   - Parking fee
   - Wallet balance
6. The user selects **Pay Offline**.
7. The module:
   - Checks the locally stored wallet balance.
   - If the balance is sufficient, deducts the fee locally.
   - Generates a unique transaction ID.
   - Saves the transaction locally with status `OFFLINE_PENDING_SYNC`.
   - Generates/displays a payment receipt.
8. If there is no internet, payment still works.
9. When internet returns, pending transactions sync automatically (status →
   `SYNCED`). Duplicate sync is prevented.
10. If the wallet balance is insufficient, the module shows **Insufficient
    Wallet Balance** and does not complete the payment.
11. The system continues working normally when internet returns.

---

## 4. Synchronization Logic

- `services/sync_service.py::synchronize_pending()` collects all local
  transactions with status `OFFLINE_PENDING_SYNC` and pushes each one.
- `synchronize_transaction()`:
  - Checks the **server** for an existing `transaction_id`. If present, it is
    `already_synced` (a duplicate) and is simply marked `SYNCED` locally —
    **no duplicate row, no double deduction**.
  - Otherwise, writes a `ServerOfflineTransaction` row in MySQL and mirrors
    the wallet balance change in `server_wallets`.
  - Marks the local transaction `SYNCED` and sets `sync_time`.
- The sync API endpoint (`/api/offline/sync`) enforces the same uniqueness
  server-side, so even manual/duplicate submissions are safe.
- `utils/connectivity.py::has_internet()` performs a lightweight TCP socket
  reachability check. If offline, payments remain pending and sync runs later
  automatically.
- Route `POST /offline-payment/sync` also triggers a manual sync.

---

## 5. API Endpoints (Synchronization)

### `POST /api/offline/sync`
Receives a batch of offline transactions from a device and records them in the
server MySQL database (duplicate-safe).

Request JSON:
```json
{
  "user_id": 1,
  "transactions": [
    {
      "transaction_id": "TXN-ABCDEF123456",
      "vehicle_number": "KA-01-AB-1234",
      "parking_id": 1,
      "amount": 60.0,
      "transaction_time": "2026-09-01T10:00:00"
    }
  ]
}
```
Response:
```json
{
  "synced": 1,
  "received": 1,
  "results": [
    {"transaction_id": "TXN-...", "status": "synced", "duplicate": false}
  ]
}
```
Re-sending the same `transaction_id` returns `"status": "already_synced"`.

### Other Offline Module Routes

| Route | Method | Purpose |
|-------|--------|---------|
| `/offline-payment` | GET | Gateway page (balance, fee, Pay Offline) |
| `/offline-payment/pay` | POST | Perform an offline wallet payment |
| `/offline-payment/sync` | POST | Manually sync pending transactions |
| `/offline-payment/history` | GET | List the user's offline payments |
| `/offline-payment/receipt/<transaction_id>` | GET | Printable receipt |
| `/offline-payment/api/balance` | GET | Wallet balance (JSON) |
| `/offline-payment/api/pending` | GET | Pending transactions (JSON) |
| `/wallet` | GET | View wallet balance |
| `/wallet/recharge` | POST | Simulated recharge |
| `/wallet/set-balance` | POST | Developer helper: set a balance |
| `/api/offline/sync` | POST | Sync API (server MySQL record) |
| `/api/offline/status` | GET | Health/connectivity check |

---

## 6. Database Schema

### Local SQLite — `instance/offline_wallet.db`

**`wallets`**
| column | type | notes |
|--------|------|-------|
| wallet_id | INTEGER | PK |
| user_id | INTEGER | UNIQUE, NOT NULL |
| balance | NUMERIC(10,2) | default 0, never negative |
| last_updated | DATETIME | updated on change |

**`offline_transactions`**
| column | type | notes |
|--------|------|-------|
| id | INTEGER | PK |
| transaction_id | VARCHAR(64) | UNIQUE, indexed |
| user_id | INTEGER | indexed |
| vehicle_number | VARCHAR(20) | NOT NULL |
| parking_id | INTEGER | NOT NULL |
| amount | NUMERIC(10,2) | NOT NULL |
| transaction_time | DATETIME | NOT NULL |
| payment_method | VARCHAR(20) | default "wallet" |
| status | ENUM | PAYMENT_SUCCESS / OFFLINE_PENDING_SYNC / SYNCED / PAYMENT_FAILED |
| sync_time | DATETIME | nullable |

### MySQL — `smart_parking` (server database)

**`server_wallets`**
| column | type |
|--------|------|
| wallet_id | INT (PK) |
| user_id | INT (UNIQUE) |
| balance | DECIMAL(10,2) |
| last_updated | DATETIME |

**`server_offline_transactions`**
| column | type |
|--------|------|
| id | INT (PK) |
| transaction_id | VARCHAR(64) (UNIQUE, indexed) |
| user_id | INT (indexed) |
| vehicle_number | VARCHAR(20) |
| parking_id | INT |
| amount | DECIMAL(10,2) |
| transaction_time | DATETIME |
| payment_method | VARCHAR(20) |
| status | VARCHAR(30) |
| synced_at | DATETIME |

---

## 7. Security (College Prototype)

- **Unique transaction IDs** (UUID-based) prevent duplicate payments/sync.
- **Duplicate transaction processing** is prevented both locally and on the
  server (idempotent sync by `transaction_id`).
- **Wallet balance is validated before deduction** — insufficient balance
  aborts the payment.
- **Transaction timestamps** are stored (`transaction_time`, `sync_time`).
- **Transaction amount is validated** (must be > 0).
- **Transaction status is maintained** through the full lifecycle.
- **Authenticated user IDs** (`login_required`, `current_user`) — users can
  only pay from their own wallet.
- **Negative wallet balances are never allowed** — balance is clamped and
  checked before every deduction.

---

## 8. Files Created / Modified

### New files
- `models/wallet.py` — local SQLite `Wallet` model.
- `models/offline_transaction.py` — local SQLite `OfflineTransaction` model.
- `models/server_wallet.py` — server MySQL `ServerWallet` model.
- `models/server_offline_transaction.py` — server MySQL
  `ServerOfflineTransaction` model.
- `services/__init__.py` — services package marker.
- `services/offline_payment.py` — core offline payment business logic.
- `services/sync_service.py` — synchronization service.
- `utils/connectivity.py` — internet connectivity detection.
- `routes/offline_payment.py` — offline payment blueprint.
- `routes/wallet.py` — wallet blueprint.
- `routes/sync_api.py` — sync API blueprint.
- `templates/offline_payment/index.html` — offline payment gateway page.
- `templates/offline_payment/receipt.html` — offline payment receipt.
- `templates/offline_payment/history.html` — payment history page.
- `templates/wallet/view.html` — wallet balance/recharge page.
- `init_offline_db.py` — creates the offline (SQLite) + server (MySQL) tables.
- `seed_offline_test.py` — seeds sample users, wallets, and test balances.
- `tests/__init__.py` — tests package marker.
- `tests/test_offline_payment.py` — 10 automated test cases.

### Modified files
- `config.py` — added `SQLALCHEMY_BINDS["offline"]` (local SQLite);
  ensured the `instance/` directory exists.
- `app.py` — imported/registered the offline module models and blueprints.
- `routes/payment.py` — made the Razorpay `checkout` route graceful when the
  device is offline (falls back to showing the Offline Payment section).
- `templates/payment/checkout.html` — added an **Offline Payment (Prepaid
  Wallet)** section; guards the Razorpay script when no order exists.
- `templates/base.html` — added **Offline Payment** and **Wallet** nav links.
- `requirements.txt` — added `pytest` and `requests` (UTF-16 preserved).

No existing feature was removed or rewritten.

---

## 9. Run the Project

Requirements: Python 3.11+, MySQL running locally with database
`smart_parking` (user `root`, password `1234` — adjust in `config.py`).

```bash
# 1. (Re)create the virtual environment and install deps
python -m venv venv
venv\Scripts\pip install -r requirements.txt

# 2. Create/seed sample data
venv\Scripts\python create_admin.py
venv\Scripts\python seed_offline_test.py

# 3. Create the offline-module tables (SQLite + MySQL)
venv\Scripts\python init_offline_db.py

# 4. Run the app
venv\Scripts\python app.py
```

Open `http://127.0.0.1:5000` and log in. Camera scanning from a phone requires
the HTTPS runner instead:

```bash
# Set PUBLIC_BASE_URL=https://<laptop-ip>:5443 in .env first.
venv\Scripts\python run_https.py
```

Open the HTTPS scanner URL on the phone and accept the local certificate
warning once. The normal HTTP page keeps manual token entry available.

---

## 10. Test the Offline Payment

1. Log in as `rahul@test.com` / `Test@123` (wallet balance ₹500.00).
2. Book a parking slot (or open **Offline Payment** from the navbar).
3. On the checkout/payment screen, click **Pay Offline**.
4. Enter the vehicle number and fee (or it is pre-filled), click
   **Pay Offline**.
5. Confirm the receipt, transaction ID, wallet balance after, and status.
6. On **Offline Payment** → **Payment History**, the transaction shows
   `OFFLINE_PENDING_SYNC` (or `SYNCED` if online).
7. While online, click **Synchronize Now** — status becomes `SYNCED`.

### Simulating offline
- Disable your Wi-Fi/internet or block port 53. The app still lets you pay
  (payments stay `OFFLINE_PENDING_SYNC`) and shows the "Offline" badge.
- Re-enable internet and click **Synchronize Now** — status becomes `SYNCED`.

### Insufficient balance
- Log in as `amit@test.com` / `Test@123` (balance ₹0.00) and try to pay —
  you will see **Insufficient Wallet Balance**.

---

## 11. Run the Automated Tests

```bash
venv\Scripts\python -m pytest tests/test_offline_payment.py -v
```

The 10 test cases:
1. Successful offline payment
2. Insuffient wallet balance
3. Payment while internet is unavailable
4. Payment synchronization after internet returns
5. Duplicate transaction prevention
6. Failed synchronization and retry
7. Multiple pending offline transactions
8. Wallet balance update
9. Correct parking fee calculation
10. Receipt generation

The tests are fully isolated — they run against temporary SQLite databases
and never touch the real MySQL database or the real local wallet file.

---

## 12. Sample Test Users

| Email | Password | Wallet Balance |
|-------|----------|----------------|
| `rahul@test.com` | `Test@123` | ₹500.00 |
| `priya@test.com` | `Test@123` | ₹100.00 |
| `amit@test.com` | `Test@123` | ₹0.00 (insufficient) |

---

## 13. How This Integrates with SmartPark AI

- **Reuses the existing booking entry/exit flow.** Parking fee calculation
  mirrors SmartPark AI's existing fee logic (`services/offline_payment.py`).
- **Drops into the existing payment screen.** The Razorpay checkout page now
  has an **Offline Payment (Prepaid Wallet)** section; if the device is
  offline, the Razorpay order fails gracefully and the user can still pay via
  the offline wallet.
- **Uses the existing auth & user system.** `current_user.id` identifies the
  payer, and each user has their own local (SQLite) wallet.
- **Keeps a clean separation of concerns.** Offline data (SQLite) is local;
  the server (MySQL) stores mirrored wallets and synced transactions. No
  existing tables or flows were altered.

---

## 14. ESP32 Gate Controller Firmware

The `esp32/` folder contains the complete gate-node firmware:

- `esp32/smartpark_gate/smartpark_gate.ino` — Wi-Fi, gate polling, servo,
  sensors, RFID, serial test commands.
- `esp32/smartpark_gate/config.example.h` — template configuration.
- `esp32/smartpark_gate/config.h` — your local configuration (git-ignored).
- `esp32/platformio.ini` — optional PlatformIO build.
- `esp32/README.md` — wiring table, setup, test and troubleshooting guide.
- `scripts/simulate_esp32.py` — host-side simulator for testing the gate
  queue and sensor endpoint without hardware.

```bash
venv\Scripts\python scripts\simulate_esp32.py --sensors
venv\Scripts\python scripts\simulate_esp32.py --watch
```

Firmware flow:

```
QR scan / RFID tap
        ↓
Flask entry authorization
        ↓
gate_commands row (PENDING)
        ↓
ESP32 polls /api/iot/gate/command
        ↓
Servo opens for GATE_OPEN_MS
        ↓
ESP32 posts /api/iot/gate/ack (ACKED)
```

The same node posts slot occupancy to `/api/iot/sensors` whenever P1–P4
change, plus a 60-second heartbeat. It sends `X-Device-Key` on every request.

---

## 15. Before You Upload to the ESP32

Complete this checklist first:

1. **Flash the database migration.** Run
   `venv\Scripts\python -m flask --app app db upgrade` (or `venv\Scripts\python init_offline_db.py`
   for the offline tables) so `gate_commands` exists.
2. **Start the backend** with `venv\Scripts\python app.py`. It must listen on
   `0.0.0.0:5000`.
3. **Find the laptop LAN IP** with `ipconfig` and confirm it matches
   `SERVER_BASE_URL` in `esp32/smartpark_gate/config.h`.
4. **Put the ESP32 and laptop on the same 2.4 GHz Wi-Fi network.**
5. **Copy the device key** from `.env` (`IOT_DEVICE_API_KEY`) into
   `DEVICE_API_KEY` in `config.h`.
6. **Allow port 5000** through Windows Firewall, or temporarily disable the
   firewall for the private network.
7. **Test the API from the laptop:**
   `venv\Scripts\python test_iot_api.py` should return HTTP 200.
8. **Confirm slots `001`–`004` exist** in the database; the sensor endpoint
   rejects any other set of slot names.
9. **For RFID,** save the card UID in `vehicles.rfid_uid` and keep
   `GATE_COMMAND_FOR_RFID=false` for the direct-open flow.
10. **Set the board and port** in Arduino IDE: ESP32 Dev Module, 115200 baud
    serial monitor, 921600 upload speed.
11. **Check the wiring** from `esp32/README.md`: servo on GPIO 13, sensors on
    32/33/25/26, RC522 on 5/18/23/19/27, common ground, external 5 V for the
    servo.
12. **Upload and watch the Serial Monitor** for `[WiFi] Connected`,
    `[Health] OK`, `[Sensors]`, and `[Gate] Command: OPEN_GATE`.

After upload, scan a paid booking QR from the phone. The ESP32 should open the
gate within roughly 1.5 seconds and acknowledge the command.

### Gate retry and status

If the ESP32 is offline when a QR is scanned, the scan page now keeps checking
the command status. When the command expires, a **Retry Gate** button appears
and queues a fresh `OPEN_GATE` command without scanning the QR again.

- `GATE_COMMAND_TTL_SECONDS` (default `120`) controls how long a command stays
  valid.
- `GATE_RETRY_WINDOW_SECONDS` (default `900`) controls how long after entry a
  retry is allowed.
- `GET /api/entry/gate/status/<command_id>` returns `PENDING`, `SENT`,
  `ACKED`, `FAILED` or `EXPIRED`.
- `POST /api/entry/gate/open` with `{"booking_id": <id>}` queues a retry.

### Same-side QR and RFID exit

The entry scanner also handles vehicle exit at the same gate:

- The first valid booking QR scan records entry and opens the gate.
- Scanning the same booking QR again while the vehicle is active records exit,
  calculates the fee from the actual entry time, writes an exit log, releases
  the slot, and opens the gate.
- A registered vehicle RFID card follows the same toggle behavior. The first
  scan enters a valid booked vehicle; the next scan for that active vehicle
  records exit.
- Repeated scans after completion are rejected and do not open the gate again.

Apply the exit migration before using this flow:

```bash
venv\Scripts\python -m flask --app app db upgrade
```

### RFID walk-in parking

An active registered RFID card can enter without an online booking. The system
allocates the first available slot, records the RFID entry time, and opens the
entry gate. On the next card scan, the system records the exit request and
calculates the amount. The owner opens the payment link or **RFID Sessions**
from the web navigation and pays from the existing wallet. Only after payment
does the backend release the slot and queue the exit-gate command.

---

## 16. Admin Dashboard, AI Analytics and Reports

The admin dashboard now includes:

- Vehicle management at `/admin/vehicles` with search, edit and delete.
- An **AI Analytics** panel with occupancy rate, predicted occupancy/bookings,
  peak entry hour, average parking duration, revenue trend, top slots and
  rule-based recommendations.
- Seven-day revenue and booking charts plus a vehicle-type breakdown.
- **Export Excel** and **Export PDF** buttons. Both reports include a summary,
  the latest bookings, all vehicles and all parking slots.

Export endpoints:

- `GET /admin/reports/export/excel`
- `GET /admin/reports/export/pdf`

Required packages are listed in `requirements.txt` (`openpyxl`, `reportlab`).
thank you