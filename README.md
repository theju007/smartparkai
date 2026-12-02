<div align="center">

<img src="docs/assets/smartpark-ai-banner.png" width="100%" alt="SmartPark AI — futuristic smart parking system banner"/>

# 🚗 SmartPark AI

### IoT-Based Smart Vehicle Parking Management System

**QR Code · RFID · ESP32 Gate Automation · Online & Offline Payments · AI Analytics**

<p>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/Flask-Web%20Backend-black?style=for-the-badge&logo=flask" alt="Flask"/>
  <img src="https://img.shields.io/badge/MySQL-Database-4479A1?style=for-the-badge&logo=mysql&logoColor=white" alt="MySQL"/>
  <img src="https://img.shields.io/badge/SQLite-Offline%20Storage-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
  <img src="https://img.shields.io/badge/ESP32-IoT-E7352C?style=for-the-badge" alt="ESP32"/>
  <img src="https://img.shields.io/badge/Status-Academic%20Prototype-0EA5E9?style=for-the-badge" alt="Academic prototype"/>
</p>

<a href="https://readme-typing-svg.demolab.com">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=18&pause=1000&color=22D3EE&center=true&vCenter=true&width=760&lines=Smarter+Parking.+Smoother+Journeys.;Automated+entry+with+QR+and+RFID.;Offline+wallet+payments+with+safe+sync.;Connected+ESP32+gate+and+slot+sensors.;Parking+insights+through+AI+analytics." alt="Animated SmartPark AI tagline"/>
</a>

<p>
  <a href="https://github.com/theju007/smartparkai">Repository</a> ·
  <a href="#-features">Features</a> ·
  <a href="#-system-architecture">Architecture</a> ·
  <a href="#-installation-and-setup">Installation</a> ·
  <a href="#-testing">Testing</a>
</p>

</div>

---

## 📌 Project Overview

**SmartPark AI** is an IoT-based smart vehicle parking management system that brings together a web application, connected hardware and data analytics to manage parking operations.

The project combines a Flask application with MySQL, QR-based entry, RFID vehicle identification, an ESP32 gate controller, IR-based parking-slot sensing, online Razorpay test-mode checkout and a simulated offline prepaid wallet. The admin dashboard provides vehicle management, occupancy insights, booking and revenue charts, and PDF/Excel report exports.

A major capability is the **offline payment module**. When internet connectivity is unavailable, a user can pay a parking fee using a locally stored simulated wallet. The transaction is recorded in SQLite and synchronized to the server-side MySQL database when connectivity returns. Duplicate transaction processing is guarded through unique transaction IDs and idempotent synchronization.

> **Project note:** SmartPark AI is an academic/college prototype. The prepaid wallet is simulated; no real-money banking or production financial processing is involved.

## ✨ Features

### 🅿️ Parking Management
- User authentication and role-based application access.
- Vehicle registration and management.
- Parking slot booking and availability management.
- Booking-based vehicle entry and exit.
- Parking duration and fee calculation.
- Slot occupancy updates from the connected sensor node.
- Slot release after the applicable checkout/payment flow.

### 📷 QR & RFID Access
- QR-code based booking entry authorization.
- RFID card identification for registered vehicles.
- Same-side QR and RFID entry/exit toggle flow.
- RFID walk-in parking for an active registered card without an online booking.
- Rejection of repeated scans after a completed session.
- Gate command acknowledgement, status checking and retry support.

### 🚦 ESP32 Gate Automation
- ESP32 Wi-Fi connection to the Flask backend.
- Gate command polling and acknowledgement.
- Servo-operated barrier control.
- IR sensor updates for parking slots P1–P4.
- Periodic device heartbeat.
- Host-side simulator for gate queue and sensor endpoint testing.

### 💳 Online & Offline Payments
- Existing Razorpay integration in Test Mode.
- Offline prepaid wallet stored locally in SQLite.
- Offline payment recording without internet connectivity.
- Parking fee calculation reused from the application's fee logic.
- Unique transaction IDs and duplicate-safe synchronization.
- Automatic and manual synchronization of pending transactions.
- Payment history and printable receipt generation.
- Wallet recharge and insufficient-balance handling.

### 📊 Admin Dashboard & Analytics
- Vehicle management with search, edit and delete.
- Occupancy rate and predicted occupancy/bookings.
- Peak entry-hour analysis.
- Average parking duration.
- Revenue trend and booking charts.
- Top parking slots and rule-based recommendations.
- Seven-day revenue and booking charts.
- Vehicle-type breakdown.
- Excel and PDF report exports.

---

## 🧰 Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, Flask |
| ORM & migrations | Flask-SQLAlchemy, Flask-Migrate |
| Authentication | Flask-Login, Bcrypt |
| Main database | MySQL |
| Offline database | SQLite |
| Frontend | HTML, CSS, Bootstrap, JavaScript |
| Online payment | Razorpay Test Mode |
| IoT controller | ESP32 DevKit |
| RFID | RC522 |
| Gate actuator | SG90 servo |
| Sensors | IR obstacle sensors |
| QR access | QR-code based entry authorization |
| Analytics | Python, pandas, scikit-learn, Matplotlib, Chart.js |
| Report generation | openpyxl, ReportLab |
| Testing | pytest |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    U[User / Admin] --> WEB[SmartPark AI Web Application]
    WEB --> FLASK[Flask Backend]
    FLASK --> AUTH[Authentication & User Management]
    FLASK --> PARK[Booking & Parking Management]
    FLASK --> ACCESS[QR / RFID Authorization]
    FLASK --> PAY[Payment Services]
    FLASK --> ANALYTICS[Admin Dashboard & Analytics]

    ACCESS --> GATE[Gate Command API]
    GATE <--> ESP[ESP32 Controller]
    ESP --> SERVO[Servo Gate]
    ESP --> RFID[RC522 RFID Reader]
    ESP --> IR[IR Slot Sensors]

    PAY --> RZP[Razorpay Test Mode]
    PAY --> WALLET[Offline Wallet - SQLite]
    WALLET --> PENDING[Pending Offline Transactions]
    PENDING --> SYNC[Offline Sync API]
    SYNC --> MYSQL[(MySQL Server Database)]

    AUTH --> MYSQL
    PARK --> MYSQL
    ANALYTICS --> MYSQL
```

### Database responsibilities

SmartPark AI uses two database engines through Flask-SQLAlchemy binds:

| Data | Storage | Purpose |
|---|---|---|
| Existing application data: users, bookings, vehicles, slots, etc. | MySQL database `smart_parking` | Main application records |
| Local wallets and pending offline transactions | SQLite `instance/offline_wallet.db` | Offline payment operation |
| Server-side wallet copies and synchronized transactions | MySQL: `server_wallets`, `server_offline_transactions` | Server-side synchronization records |

The offline module can record a wallet payment in local SQLite without requiring the MySQL server or an active internet connection.

---

## 💳 Offline Payment Module

### Why offline payment?

Parking checkout should not be blocked simply because the device temporarily loses internet connectivity. The offline wallet allows the prototype to record a payment locally and synchronize it later.

### Offline payment workflow

```mermaid
flowchart TD
    A[Vehicle checkout] --> B[Calculate parking fee]
    B --> C[Read local SQLite wallet]
    C --> D{Sufficient balance?}
    D -->|No| E[Show Insufficient Wallet Balance]
    D -->|Yes| F[Deduct simulated local balance]
    F --> G[Generate unique transaction ID]
    G --> H[Save local transaction]
    H --> I[OFFLINE_PENDING_SYNC]
    I --> J[Generate / display receipt]
    J --> K{Internet available?}
    K -->|No| L[Keep transaction pending]
    L --> K
    K -->|Yes| M[Send to synchronization API]
    M --> N{Transaction already on server?}
    N -->|Yes| O[Mark local record SYNCED]
    N -->|No| P[Create server transaction]
    P --> Q[Mirror wallet change]
    Q --> O
```

### Fee calculation

The documented parking fee logic is:

- **₹100 per hour**
- **₹100 minimum charge**

The offline payment module reuses the SmartPark AI parking-fee logic.

### Payment statuses

| Status | Description |
|---|---|
| `PAYMENT_SUCCESS` | Payment completed successfully |
| `OFFLINE_PENDING_SYNC` | Payment recorded locally and waiting for server synchronization |
| `SYNCED` | Transaction synchronized with the server |
| `PAYMENT_FAILED` | Payment did not complete |

### Synchronization safeguards

1. `synchronize_pending()` collects local transactions marked `OFFLINE_PENDING_SYNC`.
2. Each transaction is sent for server-side processing.
3. The server checks whether the `transaction_id` already exists.
4. If it exists, the transaction is treated as already synchronized; no duplicate row or second deduction is performed.
5. If it does not exist, the server transaction is recorded and the wallet change is mirrored in `server_wallets`.
6. The local transaction is marked `SYNCED` and its synchronization time is stored.
7. If connectivity is unavailable, the transaction remains pending and can be retried later.

The connectivity helper `utils/connectivity.py::has_internet()` performs a lightweight TCP socket reachability check. The synchronization service is implemented in `services/sync_service.py`.

---

## 🔌 ESP32 Gate Controller

The ESP32 gate node connects the web application's entry authorization to the physical prototype gate.

### Hardware components

| Component | Role |
|---|---|
| ESP32 DevKit V1 | Main IoT controller |
| RC522 RFID module | Reads registered RFID cards |
| RFID cards / keytags | Vehicle/user identification |
| SG90 servo motor | Opens and closes the barrier |
| IR obstacle sensors | Detects parking-slot occupancy |
| Wi-Fi network | Connects ESP32 to Flask backend |

### Pin configuration documented for the prototype

| Component | ESP32 GPIO |
|---|---:|
| Servo | GPIO 13 |
| IR sensor P1 | GPIO 32 |
| IR sensor P2 | GPIO 33 |
| IR sensor P3 | GPIO 25 |
| IR sensor P4 | GPIO 26 |
| RC522 SDA / SS | GPIO 5 |
| RC522 SCK | GPIO 18 |
| RC522 MOSI | GPIO 23 |
| RC522 MISO | GPIO 19 |
| RC522 RST | GPIO 27 |

**Power note:** Use a suitable external 5 V supply for the servo and connect the supply ground to ESP32 ground. Follow the hardware wiring guide in `esp32/README.md`.

### Gate command sequence

```mermaid
sequenceDiagram
    actor Driver
    participant App as Flask Application
    participant API as Gate API
    participant ESP as ESP32
    participant Servo

    Driver->>App: Scan booking QR / tap RFID
    App->>API: Validate access
    API->>API: Create PENDING gate command
    ESP->>API: Poll for gate command
    API-->>ESP: OPEN_GATE
    ESP->>Servo: Move gate
    ESP->>API: Send command acknowledgement
    API-->>App: Update gate command status
```

The firmware polls `/api/iot/gate/command`, opens the servo for the configured gate-open duration and posts an acknowledgement to `/api/iot/gate/ack`. The node also posts slot occupancy changes to `/api/iot/sensors` and sends a 60-second heartbeat. Device requests include the `X-Device-Key` header.

### Firmware files

```text
esp32/
├── platformio.ini
├── README.md
└── smartpark_gate/
    ├── smartpark_gate.ino
    ├── config.example.h
    └── config.h              # Local configuration; keep secrets out of Git
```

### Simulate the ESP32 node without hardware

```powershell
python scripts/simulate_esp32.py --sensors
python scripts/simulate_esp32.py --watch
```

### Before uploading firmware

- Apply the required Flask database migrations so the `gate_commands` table exists.
- Start the backend and make it reachable on the local network (the documented setup uses port `5000`).
- Set `SERVER_BASE_URL` in the local ESP32 configuration to the laptop's LAN address.
- Connect the ESP32 and laptop to the same 2.4 GHz Wi-Fi network.
- Copy the device API key from the local environment configuration into the local ESP32 configuration.
- Allow the backend port through Windows Firewall for the private network.
- Run `python test_iot_api.py` and confirm the expected HTTP 200 response.
- Confirm parking slots `001`–`004` exist in the database.
- Configure Arduino IDE for ESP32 Dev Module and the documented serial/upload settings.
- Check the wiring and watch the Serial Monitor for Wi-Fi, health, sensor and gate-command messages.

### Gate retry and status

If the ESP32 is offline when a QR code is scanned, the scan page continues checking command status. When the command expires, a **Retry Gate** action can queue a fresh `OPEN_GATE` command without scanning the QR code again.

| Setting / endpoint | Purpose |
|---|---|
| `GATE_COMMAND_TTL_SECONDS` | Gate command validity duration; documented default `120` seconds |
| `GATE_RETRY_WINDOW_SECONDS` | Retry window after entry; documented default `900` seconds |
| `GET /api/entry/gate/status/<command_id>` | Returns `PENDING`, `SENT`, `ACKED`, `FAILED` or `EXPIRED` |
| `POST /api/entry/gate/open` | Queues a retry using a booking ID |

### Same-side QR and RFID exit

- The first valid booking QR scan records vehicle entry and opens the gate.
- Scanning the same booking QR again while the vehicle is active records exit, calculates the fee using the actual entry time, writes an exit log, releases the slot and opens the gate.
- A registered RFID card follows the same entry/exit toggle behavior for an active booked vehicle.
- Repeated scans after completion are rejected and do not open the gate again.
- Apply the required database migration before using the exit flow.

### RFID walk-in parking

An active registered RFID card can enter without an online booking. The system allocates the first available slot, records the RFID entry time and opens the gate. On the next card scan, the system records an exit request and calculates the amount. The owner can open the payment link or use **RFID Sessions** from the web navigation and pay from the existing wallet. The backend releases the slot and queues the exit-gate command only after payment.

---

## 📊 Admin Dashboard, AI Analytics & Reports

The admin dashboard includes:

- Vehicle management at `/admin/vehicles` with search, edit and delete.
- Occupancy rate and predicted occupancy/bookings.
- Peak entry hour and average parking duration.
- Revenue trends, top slots and rule-based recommendations.
- Seven-day revenue and booking charts.
- Vehicle-type breakdown.
- Excel and PDF export options.

### Report export endpoints

| Endpoint | Method | Output |
|---|---|---|
| `/admin/reports/export/excel` | GET | Excel report |
| `/admin/reports/export/pdf` | GET | PDF report |

The exported reports include a summary, latest bookings, all vehicles and all parking slots. Required packages are listed in `requirements.txt`, including `openpyxl` and `reportlab`.

---

## 📡 API Reference

### Offline payment and wallet routes

| Route | Method | Purpose |
|---|---|---|
| `/offline-payment` | GET | Offline payment gateway page |
| `/offline-payment/pay` | POST | Perform an offline wallet payment |
| `/offline-payment/sync` | POST | Manually synchronize pending transactions |
| `/offline-payment/history` | GET | List offline payments |
| `/offline-payment/receipt/<transaction_id>` | GET | Printable payment receipt |
| `/offline-payment/api/balance` | GET | Wallet balance in JSON |
| `/offline-payment/api/pending` | GET | Pending transactions in JSON |
| `/wallet` | GET | View wallet balance |
| `/wallet/recharge` | POST | Simulated wallet recharge |
| `/wallet/set-balance` | POST | Developer helper to set a balance |
| `/api/offline/sync` | POST | Server synchronization API |
| `/api/offline/status` | GET | Connectivity / health status |

### ESP32 and gate routes

| Route | Method | Purpose |
|---|---|---|
| `/api/iot/gate/command` | As configured by firmware | ESP32 gate command polling |
| `/api/iot/gate/ack` | As configured by firmware | Gate command acknowledgement |
| `/api/iot/sensors` | As configured by firmware | Parking-slot sensor updates |
| `/api/entry/gate/status/<command_id>` | GET | Gate command status |
| `/api/entry/gate/open` | POST | Queue a gate-open retry |

> The HTTP methods for the IoT polling/acknowledgement routes should be confirmed against the current route implementation and firmware before integrating another client.

### Offline synchronization request example

`POST /api/offline/sync`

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

Example response:

```json
{
  "synced": 1,
  "received": 1,
  "results": [
    {
      "transaction_id": "TXN-ABCDEF123456",
      "status": "synced",
      "duplicate": false
    }
  ]
}
```

Resending the same `transaction_id` returns an `already_synced` result rather than creating a duplicate transaction.

---

## 🗃️ Database Schema

### Local SQLite — `instance/offline_wallet.db`

**`wallets`**

| Column | Type | Notes |
|---|---|---|
| `wallet_id` | INTEGER | Primary key |
| `user_id` | INTEGER | Unique, not null |
| `balance` | NUMERIC(10,2) | Default 0; never negative |
| `last_updated` | DATETIME | Updated on change |

**`offline_transactions`**

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `transaction_id` | VARCHAR(64) | Unique, indexed |
| `user_id` | INTEGER | Indexed |
| `vehicle_number` | VARCHAR(20) | Not null |
| `parking_id` | INTEGER | Not null |
| `amount` | NUMERIC(10,2) | Not null |
| `transaction_time` | DATETIME | Not null |
| `payment_method` | VARCHAR(20) | Default `wallet` |
| `status` | ENUM | Payment lifecycle status |
| `sync_time` | DATETIME | Nullable |

### MySQL — `smart_parking`

**`server_wallets`**

| Column | Type |
|---|---|
| `wallet_id` | INT (PK) |
| `user_id` | INT (UNIQUE) |
| `balance` | DECIMAL(10,2) |
| `last_updated` | DATETIME |

**`server_offline_transactions`**

| Column | Type |
|---|---|
| `id` | INT (PK) |
| `transaction_id` | VARCHAR(64) (UNIQUE, indexed) |
| `user_id` | INT (indexed) |
| `vehicle_number` | VARCHAR(20) |
| `parking_id` | INT |
| `amount` | DECIMAL(10,2) |
| `transaction_time` | DATETIME |
| `payment_method` | VARCHAR(20) |
| `status` | VARCHAR(30) |
| `synced_at` | DATETIME |

---

## 📁 Project Structure

The following tree highlights the files and modules described in the project documentation. Other application modules and templates may also exist in the repository.

```text
smartparkai/
│
├── app.py
├── config.py
├── extensions.py
├── requirements.txt
├── create_admin.py
├── init_offline_db.py
├── seed_offline_test.py
├── run_https.py
├── test_iot_api.py
│
├── models/
│   ├── wallet.py
│   ├── offline_transaction.py
│   ├── server_wallet.py
│   └── server_offline_transaction.py
│
├── routes/
│   ├── offline_payment.py
│   ├── wallet.py
│   └── sync_api.py
│
├── services/
│   ├── __init__.py
│   ├── offline_payment.py
│   └── sync_service.py
│
├── utils/
│   └── connectivity.py
│
├── templates/
│   ├── offline_payment/
│   │   ├── index.html
│   │   ├── receipt.html
│   │   └── history.html
│   ├── wallet/
│   │   └── view.html
│   ├── payment/
│   │   └── checkout.html
│   └── base.html
│
├── esp32/
│   ├── platformio.ini
│   ├── README.md
│   └── smartpark_gate/
│       ├── smartpark_gate.ino
│       ├── config.example.h
│       └── config.h
│
├── scripts/
│   └── simulate_esp32.py
│
├── tests/
│   ├── __init__.py
│   └── test_offline_payment.py
│
├── docs/
│   └── assets/
│       └── smartpark-ai-banner.png
│
└── instance/
    └── offline_wallet.db
```

---

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.11+
- MySQL Server
- Git
- Windows PowerShell (commands below use Windows virtual-environment paths)
- ESP32 hardware for physical gate testing (optional for web-app testing)

### 1. Clone the repository

```powershell
git clone https://github.com/theju007/smartparkai.git
cd smartparkai
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
venv\Scripts\activate
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Create the MySQL database

Open MySQL and run:

```sql
CREATE DATABASE smart_parking;
```

Configure the database connection using the settings expected by your application in `config.py` and/or your local environment configuration.

**Important:** Do not copy real database passwords, secret keys, Razorpay credentials or IoT device keys into this README or commit them to Git.

### 5. Configure local environment values

If the application reads settings from a `.env` file, create one locally. Example placeholders:

```env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=mysql+pymysql://YOUR_DB_USER:YOUR_DB_PASSWORD@localhost/smart_parking
PUBLIC_BASE_URL=http://YOUR_LAN_IP:5000
IOT_DEVICE_API_KEY=replace-with-your-device-key
```

Use the exact variable names and connection format expected by the current project configuration. Keep `.env` and local hardware secrets out of version control.

### 6. Initialize application data and offline tables

```powershell
python create_admin.py
python seed_offline_test.py
python init_offline_db.py
```

If the application uses Flask-Migrate, apply the project migrations:

```powershell
python -m flask --app app db upgrade
```

### 7. Run the application

```powershell
python app.py
```

Open the application:

```text
http://127.0.0.1:5000
```

Log in using an account created for your local environment.

### 8. Optional: run the HTTPS scanner server

The documented phone-camera QR scanning setup uses the HTTPS runner. Configure `PUBLIC_BASE_URL` for your local HTTPS/LAN setup as required by the application, then run:

```powershell
python run_https.py
```

Open the HTTPS scanner URL on the phone and accept the local certificate warning once if prompted. The normal HTTP page keeps manual token entry available.

---

## 🧪 Testing

Run the offline payment tests:

```powershell
python -m pytest tests/test_offline_payment.py -v
```

The project documentation lists **10 automated test cases**:

1. Successful offline payment.
2. Insufficient wallet balance.
3. Payment while internet is unavailable.
4. Payment synchronization after internet returns.
5. Duplicate transaction prevention.
6. Failed synchronization and retry.
7. Multiple pending offline transactions.
8. Wallet balance update.
9. Correct parking fee calculation.
10. Receipt generation.

The tests are documented as isolated: they run against temporary SQLite databases and do not touch the real MySQL database or the normal local wallet file.

### Manual offline-payment test flow

1. Start the application and log in with a local test account.
2. Book a parking slot, or open **Offline Payment** from the navigation bar.
3. On the checkout/payment screen, choose **Pay Offline**.
4. Enter the vehicle number and fee if they are not already populated.
5. Complete the simulated wallet payment.
6. Check the receipt, transaction ID, updated wallet balance and payment status.
7. Open **Offline Payment → Payment History** and inspect the transaction status.
8. When online, select **Synchronize Now** and verify that the transaction becomes `SYNCED`.

### Simulate no internet

- Disable Wi-Fi/internet or otherwise make the connectivity check fail.
- Make an offline wallet payment; it should remain `OFFLINE_PENDING_SYNC`.
- Restore connectivity and trigger synchronization.
- Confirm the transaction status becomes `SYNCED`.

### Test insufficient balance

Use a local test account with a zero or insufficient wallet balance. The payment should show **Insufficient Wallet Balance** and must not complete.

---

## 👥 Sample Test Accounts

The source project documentation lists these seeded test accounts:

| Email | Password | Starting wallet balance |
|---|---|---:|
| `rahul@test.com` | `Test@123` | ₹500.00 |
| `priya@test.com` | `Test@123` | ₹100.00 |
| `amit@test.com` | `Test@123` | ₹0.00 |

> These are prototype test credentials, not production accounts. Use them only in a controlled local environment. Remove or change seeded credentials before sharing a public deployment.

---

## 🔐 Security & Reliability

The documented prototype includes the following safeguards:

- Unique transaction IDs are used to identify offline payments.
- Duplicate transaction processing is checked locally and server-side.
- Wallet balance is validated before deduction.
- Insufficient-balance payments do not complete.
- Transaction amounts must be greater than zero.
- Transaction and synchronization timestamps are stored.
- Payment status is tracked through its lifecycle.
- Authenticated user context is used to associate a payment with its owner.
- Users are restricted to paying from their own wallet.
- Negative wallet balances are prevented by the payment validation logic.

**Deployment reminder:** This is a college prototype, not a production financial platform. Review authentication, authorization, secret management, API validation, transport security, database permissions and payment reconciliation before any real-world deployment.

---

## 🧩 Files Added / Modified for the Offline Payment Module

### New files

| File | Responsibility |
|---|---|
| `models/wallet.py` | Local SQLite wallet model |
| `models/offline_transaction.py` | Local offline transaction model |
| `models/server_wallet.py` | Server MySQL wallet model |
| `models/server_offline_transaction.py` | Server transaction model |
| `services/__init__.py` | Services package marker |
| `services/offline_payment.py` | Offline payment business logic |
| `services/sync_service.py` | Pending transaction synchronization |
| `utils/connectivity.py` | Internet connectivity detection |
| `routes/offline_payment.py` | Offline payment routes |
| `routes/wallet.py` | Wallet routes |
| `routes/sync_api.py` | Synchronization API routes |
| `templates/offline_payment/index.html` | Offline payment gateway |
| `templates/offline_payment/receipt.html` | Payment receipt |
| `templates/offline_payment/history.html` | Offline payment history |
| `templates/wallet/view.html` | Wallet balance/recharge page |
| `init_offline_db.py` | Initializes offline and server tables |
| `seed_offline_test.py` | Seeds sample test users and wallets |
| `tests/test_offline_payment.py` | Offline payment test suite |

### Modified files

| File | Change |
|---|---|
| `config.py` | Added offline SQLite SQLAlchemy bind and instance-directory handling |
| `app.py` | Registered offline models and blueprints |
| `routes/payment.py` | Made Razorpay checkout graceful when the device is offline |
| `templates/payment/checkout.html` | Added Offline Payment section and guarded Razorpay script |
| `templates/base.html` | Added Offline Payment and Wallet navigation links |
| `requirements.txt` | Added `pytest` and `requests` |

The project documentation states that existing features were preserved and no existing feature was removed or rewritten as part of the offline payment addition.

---

## 🛣️ Future Enhancements

Potential directions for further development:

- Add a recorded end-to-end hardware demonstration.
- Expand real-time parking monitoring and device diagnostics.
- Improve analytics evaluation and parking-demand forecasting.
- Add richer operational reports and monitoring.
- Perform a security review before any production deployment.
- Improve mobile usability and accessibility.

---

## 👨‍💻 Author

<div align="center">

### Thejas S Gowda

**BE — Artificial Intelligence & Machine Learning**

<a href="https://github.com/theju007">
  <img src="https://img.shields.io/badge/GitHub-theju007-181717?style=for-the-badge&logo=github" alt="GitHub profile"/>
</a>
<a href="https://www.linkedin.com/in/thejas-s-gowda/">
  <img src="https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin" alt="LinkedIn profile"/>
</a>

</div>

---

<div align="center">

### ⭐ If you find this project interesting, consider starring the repository!

**SmartPark AI — Smarter Parking. Smoother Journeys.**

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,100:0891b2&height=110&section=footer" width="100%" alt="SmartPark AI footer"/>

</div>
