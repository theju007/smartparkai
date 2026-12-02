::: {align="center"}
`<img src="https://capsule-render.vercel.app/api?type=venom&height=220&color=0:0f172a,50:123b5d,100:06b6d4&text=SmartPark%20AI&fontColor=ffffff&fontSize=68&fontAlignY=42&desc=Intelligent%20IoT%20Parking%20%7C%20QR%20%7C%20RFID%20%7C%20Offline%20Payments&descAlignY=63&descSize=17" width="100%" alt="SmartPark AI banner"/>`{=html}

`<a href="https://git.io/typing-svg">`{=html}
`<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=19&pause=1000&color=22D3EE&center=true&vCenter=true&width=760&lines=Smarter+Parking.+Smoother+Journeys.;IoT-powered+vehicle+parking+management.;QR+%2B+RFID+gate+access.;Offline+wallet+payments+with+safe+sync.;AI-driven+parking+insights." alt="Typing SVG"/>`{=html}
`</a>`{=html}

```{=html}
<p>
```
`<img src="https://img.shields.io/badge/Project-College%20Prototype-0ea5e9?style=for-the-badge" alt="College prototype"/>`{=html}
`<img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>`{=html}
`<img src="https://img.shields.io/badge/Flask-Backend-000000?style=for-the-badge&logo=flask" alt="Flask"/>`{=html}
`<img src="https://img.shields.io/badge/IoT-ESP32-DC6B24?style=for-the-badge" alt="IoT"/>`{=html}
`<img src="https://img.shields.io/badge/Database-MySQL%20%2B%20SQLite-4479A1?style=for-the-badge&logo=mysql&logoColor=white" alt="Databases"/>`{=html}
```{=html}
</p>
```
**An integrated smart parking prototype combining web technology, IoT
hardware, secure gate access, digital payments and parking analytics.**

[Features](#-core-features) · [Architecture](#-system-architecture) ·
[Setup](#-getting-started) · [API](#-api-reference) ·
[Testing](#-testing)
:::

------------------------------------------------------------------------

## 🚘 About the Project

**SmartPark AI** is an IoT-based smart vehicle parking management system
designed to improve the way parking facilities manage vehicle entry,
exit, payments and parking-space availability.

The project brings together a Flask web application, MySQL database,
ESP32 gate controller, RFID identification, QR-based access and an
offline prepaid wallet. It also provides an administration dashboard
with parking analytics and report exports.

A key capability is its **offline payment workflow**: a user can pay a
parking fee from a locally stored simulated wallet even when internet
connectivity is unavailable. Pending transactions are synchronized with
the server when connectivity returns.

> **Project scope:** This is a college prototype. Wallet balances and
> offline payments are simulated; no real-money banking is performed.

## ✨ Core Features

```{=html}
<table>
```
```{=html}
<tr>
```
```{=html}
<td width="50%" valign="top">
```
### 🅿️ Smart Parking

-   User authentication and vehicle management
-   Parking slot booking and availability
-   Entry-time and exit-time tracking
-   Parking fee calculation
-   Slot release after successful checkout

### 📲 Smart Gate Access

-   QR-code based vehicle access
-   RFID card-based identification
-   ESP32 gate controller integration
-   Servo-operated gate
-   Gate command acknowledgement and retry

```{=html}
</td>
```
```{=html}
<td width="50%" valign="top">
```
### 💳 Payment System

-   Existing Razorpay test-mode checkout
-   Offline prepaid wallet
-   Local transaction recording
-   Printable payment receipts
-   Payment history and wallet balance
-   Automatic pending-payment synchronization

### 📊 Admin & Analytics

-   Vehicle and parking-slot management
-   Occupancy and booking insights
-   Peak entry-hour analysis
-   Revenue and parking-duration trends
-   Excel and PDF report exports

```{=html}
</td>
```
```{=html}
</tr>
```
```{=html}
</table>
```
## 🧠 What Makes SmartPark AI Different?

  -----------------------------------------------------------------------
  Capability                          How it helps
  ----------------------------------- -----------------------------------
  Offline-first wallet                Allows simulated wallet payments
                                      without internet

  Dual storage approach               Uses local SQLite for offline
                                      records and MySQL for server data

  Idempotent synchronization          Prevents duplicate transaction
                                      records during sync

  QR + RFID access                    Supports two vehicle identification
                                      methods

  ESP32 gate control                  Connects web authorization to
                                      physical gate movement

  AI Analytics dashboard              Presents occupancy, booking and
                                      revenue insights
  -----------------------------------------------------------------------

## 🖥️ Screenshots & Demo

> Add your real application screenshots and short GIF recordings to the
> repository. Suggested paths are shown below; replace them with your
> actual image filenames.

::: {align="center"}
  Application            Suggested screenshot
  ---------------------- ----------------------------------------
  Main dashboard         `docs/screenshots/dashboard.png`
  Parking slot layout    `docs/screenshots/parking-slots.png`
  QR entry scanner       `docs/screenshots/qr-entry.png`
  Offline wallet         `docs/screenshots/offline-wallet.png`
  Payment receipt        `docs/screenshots/payment-receipt.png`
  Admin AI analytics     `docs/screenshots/ai-analytics.png`
  ESP32 gate prototype   `docs/screenshots/esp32-gate.jpg`
:::

When you add the screenshots, display them using Markdown, for example:

``` md
![SmartPark AI Dashboard](docs/screenshots/dashboard.png)
```

For an animated demo, record a short GIF and add it like this:

``` md
![SmartPark AI Demo](docs/demos/smartpark-demo.gif)
```

## 🏗️ System Architecture

``` mermaid
flowchart TD
    A[User / Admin] --> B[SmartPark AI Web Application]
    B --> C[Flask Backend]
    C --> D[Authentication and Booking]
    C --> E[QR / RFID Authorization]
    C --> F[Payment Services]
    C --> G[Admin Analytics]
    E --> H[Gate Command API]
    H --> I[ESP32 Controller]
    I --> J[Servo Gate]
    I --> K[IR Sensors and RFID Reader]
    F --> L[Online Razorpay Test Mode]
    F --> M[Offline Wallet - SQLite]
    M --> N[Pending Transactions]
    N --> O{Internet Available?}
    O -->|Yes| P[Sync API]
    O -->|No| N
    P --> Q[MySQL Server Database]
    D --> Q
    G --> Q
```

### Technology Stack

  Layer            Technologies
  ---------------- ----------------------------------------------------
  Backend          Python, Flask, Flask-SQLAlchemy
  Authentication   Flask-Login, Bcrypt
  Database         MySQL, SQLite
  Frontend         HTML, CSS, Bootstrap, JavaScript
  Payment          Razorpay Test Mode, simulated offline wallet
  IoT hardware     ESP32, RC522 RFID, SG90 servo, IR sensors
  QR access        QR-code based entry authorization
  Analytics        Python, pandas, scikit-learn, Matplotlib, Chart.js
  Reports          openpyxl, ReportLab
  Testing          pytest

## 🔄 Offline Payment Workflow

The offline wallet is designed to keep the payment process available
when the internet connection is interrupted.

``` mermaid
flowchart TD
    A[Vehicle checkout] --> B[Calculate parking fee]
    B --> C[Read local wallet balance]
    C --> D{Enough balance?}
    D -->|No| E[Show insufficient balance]
    D -->|Yes| F[Deduct simulated wallet amount]
    F --> G[Create unique transaction ID]
    G --> H[Save transaction in local SQLite]
    H --> I[Set OFFLINE_PENDING_SYNC]
    I --> J[Generate receipt]
    J --> K{Internet available?}
    K -->|No| L[Keep transaction pending]
    L --> K
    K -->|Yes| M[Send transaction to sync API]
    M --> N{Already recorded on server?}
    N -->|Yes| O[Mark local transaction SYNCED]
    N -->|No| P[Save server transaction]
    P --> Q[Update server wallet record]
    Q --> O
```

### Payment statuses

  -----------------------------------------------------------------------
  Status                              Meaning
  ----------------------------------- -----------------------------------
  `PAYMENT_SUCCESS`                   Payment completed successfully

  `OFFLINE_PENDING_SYNC`              Payment recorded locally and
                                      awaiting synchronization

  `SYNCED`                            Transaction synchronized with the
                                      server

  `PAYMENT_FAILED`                    Payment did not complete
  -----------------------------------------------------------------------

### Synchronization safeguards

-   Every offline payment receives a unique transaction ID.
-   The server checks whether the transaction ID already exists.
-   Duplicate submissions are treated as already synchronized.
-   Wallet balance is checked before a deduction.
-   Failed synchronization can be retried later.
-   Local payment records remain available while the device is offline.

## 🔌 ESP32 Gate Controller

The ESP32 node connects the software authorization workflow to the
physical gate prototype.

**Firmware location:** `esp32/smartpark_gate/`

  Component      Purpose
  -------------- ----------------------------------
  ESP32 DevKit   Main gate controller
  RC522          RFID card reader
  SG90 servo     Gate movement
  IR sensors     Parking-slot occupancy detection
  Wi-Fi          Communication with Flask backend

### Gate authorization flow

``` mermaid
sequenceDiagram
    actor Driver
    participant App as Flask Application
    participant API as Gate API
    participant ESP as ESP32
    participant Servo

    Driver->>App: Scan QR / tap RFID
    App->>API: Validate entry authorization
    API->>API: Create PENDING gate command
    ESP->>API: Poll for gate command
    API-->>ESP: OPEN_GATE command
    ESP->>Servo: Open gate
    ESP->>API: Send ACK
    API-->>App: Gate command acknowledged
```

The firmware also reports parking-slot occupancy changes to
`/api/iot/sensors` and sends a periodic heartbeat. Device requests use
the `X-Device-Key` header.

### Firmware files

``` text
esp32/
├── platformio.ini
├── README.md
└── smartpark_gate/
    ├── smartpark_gate.ino
    ├── config.example.h
    └── config.h              # Local configuration; do not commit secrets
```

### Hardware configuration

  Hardware            GPIO / connection
  ------------------- ---------------------
  Servo               GPIO 13
  IR sensors P1--P4   GPIO 32, 33, 25, 26
  RC522 SDA / SS      GPIO 5
  RC522 SCK           GPIO 18
  RC522 MOSI          GPIO 23
  RC522 MISO          GPIO 19
  RC522 RST           GPIO 27

Use a suitable external 5 V supply for the servo and connect the grounds
together. Check the hardware guide in `esp32/README.md` before wiring.

### Run the ESP32 simulator

``` bash
venv\Scripts\python scripts/simulate_esp32.py --sensors
venv\Scripts\python scripts/simulate_esp32.py --watch
```

## 📡 API Reference

### Offline payment routes

  ---------------------------------------------------------------------------------------------
  Endpoint                                      Method                  Purpose
  --------------------------------------------- ----------------------- -----------------------
  `/offline-payment`                            GET                     Offline payment gateway

  `/offline-payment/pay`                        POST                    Make an offline wallet
                                                                        payment

  `/offline-payment/sync`                       POST                    Manually synchronize
                                                                        pending payments

  `/offline-payment/history`                    GET                     View offline payment
                                                                        history

  `/offline-payment/receipt/<transaction_id>`   GET                     View printable receipt

  `/offline-payment/api/balance`                GET                     Get wallet balance

  `/offline-payment/api/pending`                GET                     Get pending
                                                                        transactions

  `/wallet`                                     GET                     View wallet

  `/wallet/recharge`                            POST                    Simulated wallet
                                                                        recharge

  `/wallet/set-balance`                         POST                    Developer balance
                                                                        helper

  `/api/offline/sync`                           POST                    Synchronize
                                                                        transactions with
                                                                        server

  `/api/offline/status`                         GET                     Check offline module
                                                                        status
  ---------------------------------------------------------------------------------------------

### Offline synchronization API

**`POST /api/offline/sync`**

Example request:

``` json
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

``` json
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

Resending an existing transaction ID returns an `already_synced` result
rather than creating a duplicate transaction.

### Other connected functionality

  Endpoint                                Purpose
  --------------------------------------- ------------------------------
  `/api/iot/gate/command`                 ESP32 gate command polling
  `/api/iot/gate/ack`                     Gate command acknowledgement
  `/api/iot/sensors`                      Slot sensor updates
  `/api/entry/gate/status/<command_id>`   Check gate command status
  `/api/entry/gate/open`                  Queue a gate-open retry
  `/admin/reports/export/excel`           Export Excel report
  `/admin/reports/export/pdf`             Export PDF report

## 🗄️ Database Design

SmartPark AI uses separate storage for the main application and offline
payment records.

  --------------------------------------------------------------------------------------
  Database                       Tables / data                   Responsibility
  ------------------------------ ------------------------------- -----------------------
  MySQL `smart_parking`          Users, bookings, vehicles,      Main application
                                 slots and application data      database

  Local SQLite                   `wallets`,                      Local wallet and
  `instance/offline_wallet.db`   `offline_transactions`          offline payment records

  MySQL `smart_parking`          `server_wallets`,               Server-side wallet
                                 `server_offline_transactions`   mirror and synchronized
                                                                 transactions
  --------------------------------------------------------------------------------------

### Offline transaction structure

  Field                       Description
  --------------------------- ----------------------------------
  `transaction_id`            Unique transaction identifier
  `user_id`                   User associated with the payment
  `vehicle_number`            Vehicle registration number
  `parking_id`                Parking reference
  `amount`                    Payment amount
  `transaction_time`          Time of transaction
  `payment_method`            Payment method, default `wallet`
  `status`                    Current transaction status
  `sync_time` / `synced_at`   Synchronization timestamp

## 📁 Project Structure

The following is a feature-oriented overview of important files
described in this project documentation. Your complete repository may
contain additional files.

``` text
SmartPark-AI/
│
├── app.py
├── config.py
├── requirements.txt
├── create_admin.py
├── init_offline_db.py
├── seed_offline_test.py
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
│   ├── offline_payment.py
│   └── sync_service.py
│
├── utils/
│   └── connectivity.py
│
├── templates/
│   ├── offline_payment/
│   ├── wallet/
│   ├── payment/
│   └── base.html
│
├── esp32/
│   ├── platformio.ini
│   ├── README.md
│   └── smartpark_gate/
│
├── scripts/
│   └── simulate_esp32.py
│
├── tests/
│   └── test_offline_payment.py
│
├── docs/
│   ├── screenshots/
│   └── demos/
│
└── instance/
    └── offline_wallet.db
```

## ⚙️ Getting Started

### Prerequisites

-   Python 3.11 or later
-   MySQL Server
-   Git
-   Windows PowerShell for the commands below
-   ESP32 hardware (optional for web-app testing)

### 1. Clone the repository

``` bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
cd YOUR_REPOSITORY
```

Replace the repository URL with your actual GitHub repository URL.

### 2. Create and activate a virtual environment

``` powershell
python -m venv venv
venv\Scripts\activate
```

### 3. Install dependencies

``` powershell
pip install -r requirements.txt
```

### 4. Configure MySQL

Create the application database:

``` sql
CREATE DATABASE smart_parking;
```

Configure your database connection in `config.py` or your environment
configuration. Use your own local credentials; do not publish passwords
or secret keys in GitHub.

### 5. Configure environment variables

Create a local `.env` file if your application configuration uses
environment variables.

Example placeholders:

``` env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=mysql+pymysql://YOUR_DB_USER:YOUR_DB_PASSWORD@localhost/smart_parking
PUBLIC_BASE_URL=http://YOUR_LAN_IP:5000
IOT_DEVICE_API_KEY=replace-with-your-device-key
```

Use the exact variable names and configuration format expected by your
current application. Keep `.env`, local device configuration and real
credentials out of version control.

### 6. Initialize application data

Run the setup commands used by this project:

``` powershell
python create_admin.py
python seed_offline_test.py
python init_offline_db.py
```

If your database schema uses Flask-Migrate, apply the required
migrations as well:

``` powershell
python -m flask --app app db upgrade
```

### 7. Start the application

``` powershell
python app.py
```

Open:

``` text
http://127.0.0.1:5000
```

### 8. Optional: HTTPS scanner access

For phone-camera QR scanning in the local network, configure the HTTPS
runner and the correct local base URL as required by your project:

``` powershell
python run_https.py
```

Use the HTTPS scanner URL on your phone and follow your local
certificate setup instructions.

## 🧪 Testing

Run the offline payment test suite:

``` powershell
python -m pytest tests/test_offline_payment.py -v
```

The documented test suite contains **10 automated test cases**:

1.  Successful offline payment
2.  Insufficient wallet balance
3.  Payment while internet is unavailable
4.  Synchronization after internet returns
5.  Duplicate transaction prevention
6.  Failed synchronization and retry
7.  Multiple pending offline transactions
8.  Wallet balance update
9.  Parking fee calculation
10. Receipt generation

The tests use temporary SQLite databases so they do not modify the
normal local wallet file or the real MySQL database.

## 👤 Sample Test Accounts

These are sample credentials described for local prototype testing. Use
them only in a controlled development environment; change or remove
seeded credentials before any public deployment.

  Email              Password       Starting wallet balance
  ------------------ ------------ -------------------------
  `rahul@test.com`   `Test@123`                     ₹500.00
  `priya@test.com`   `Test@123`                     ₹100.00
  `amit@test.com`    `Test@123`                       ₹0.00

## 🛡️ Security & Reliability Notes

-   Authentication is used to associate payments with the logged-in
    user.
-   Wallet balance is validated before a payment deduction.
-   Negative wallet balances are prevented by the payment logic.
-   Transaction amounts must be greater than zero.
-   Unique transaction IDs and server-side duplicate checks support
    idempotent synchronization.
-   Payment and synchronization timestamps are maintained.
-   Keep application secrets, database passwords and ESP32 device keys
    private.
-   The offline wallet is simulated and should not be treated as a
    production financial system.

## 🧭 Future Enhancements

Potential next steps for the prototype include:

-   Add a live hardware demonstration video.
-   Improve offline synchronization monitoring and diagnostics.
-   Add richer parking-demand forecasting and model evaluation.
-   Expand hardware fault detection and gate telemetry.
-   Add deployment documentation and production security review.
-   Improve accessibility and mobile responsiveness.

## 🧑‍💻 Author

::: {align="center"}
**Thejas S Gowda**

BE -- Artificial Intelligence & Machine Learning

`<a href="https://github.com/theju007">`{=html}
`<img src="https://img.shields.io/badge/GitHub-theju007-181717?style=for-the-badge&logo=github" alt="GitHub profile"/>`{=html}
`</a>`{=html}
`<a href="https://www.linkedin.com/in/thejas-s-gowda/">`{=html}
`<img src="https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin" alt="LinkedIn profile"/>`{=html}
`</a>`{=html}
:::

## 🙌 Acknowledgements

Built as an academic prototype to explore the integration of web
development, databases, IoT hardware, payment workflows and data
analytics in a practical parking-management use case.

------------------------------------------------------------------------

::: {align="center"}
**⭐ If you find this project interesting, consider giving the
repository a star!**

`<sub>`{=html}SmartPark AI · Intelligent Parking Management
Prototype`</sub>`{=html}

`<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,100:0891b2&height=100&section=footer" width="100%" alt="Footer banner"/>`{=html}
:::
