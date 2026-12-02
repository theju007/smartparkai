#include "config.h"

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

#if ENABLE_RFID
#include <SPI.h>
#include <MFRC522.h>
#endif

Servo gateServo;

#if ENABLE_RFID
MFRC522 rfid(RFID_SS_PIN, RFID_RST_PIN);
#endif

bool gateIsOpen = false;
unsigned long gateOpenedAt = 0;

bool sensorState[4] = {false, false, false, false};
bool sensorStateValid = false;
unsigned long lastSensorPostAt = 0;
unsigned long lastSensorAttemptAt = 0;

unsigned long lastGatePollAt = 0;
unsigned long lastHealthCheckAt = 0;
unsigned long lastWiFiAttemptAt = 0;

unsigned long lastRfidPollAt = 0;
unsigned long lastRfidAt = 0;
String lastRfidUid = "";

const int sensorPins[4] = {
  SENSOR_PIN_P1,
  SENSOR_PIN_P2,
  SENSOR_PIN_P3,
  SENSOR_PIN_P4
};

const char *sensorNames[4] = {"P1", "P2", "P3", "P4"};

void beep(unsigned int frequency, unsigned long duration) {
  tone(BUZZER_PIN, frequency, duration);
}

void setStatusLed(bool on) {
  digitalWrite(STATUS_LED_PIN, on ? HIGH : LOW);
}

int httpRequest(const String &method, const String &path,
                const String &body, String &response) {
  response = "";

  if (WiFi.status() != WL_CONNECTED) {
    return -1;
  }

  WiFiClient client;
  HTTPClient http;
  String url = String(SERVER_BASE_URL) + path;

  http.setTimeout(HTTP_TIMEOUT_MS);
  http.setReuse(false);

  if (!http.begin(client, url)) {
    return -2;
  }

  http.addHeader("X-Device-Key", DEVICE_API_KEY);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Connection", "close");

  int statusCode = -3;

  if (method == "GET") {
    statusCode = http.GET();
  } else if (method == "POST") {
    statusCode = http.POST(body);
  }

  response = http.getString();
  http.end();

  Serial.print("[HTTP] ");
  Serial.print(method);
  Serial.print(" ");
  Serial.print(path);
  Serial.print(" -> ");
  Serial.println(statusCode);

  if (response.length() > 0) {
    Serial.println(response);
  }

  return statusCode;
}

void connectWiFi() {
  Serial.print("[WiFi] Connecting to ");
  Serial.println(WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.persistent(false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startedAt = millis();

  while (WiFi.status() != WL_CONNECTED &&
         millis() - startedAt < WIFI_CONNECT_TIMEOUT_MS) {
    delay(250);
    Serial.print(".");
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[WiFi] Connected, IP: ");
    Serial.println(WiFi.localIP());
    setStatusLed(true);
  } else {
    Serial.println("[WiFi] Connection failed, will retry");
    setStatusLed(false);
  }
}

bool ensureWiFi() {
  if (WiFi.status() == WL_CONNECTED) {
    setStatusLed(true);
    return true;
  }

  setStatusLed(false);

  if (millis() - lastWiFiAttemptAt < WIFI_RECONNECT_INTERVAL_MS) {
    return false;
  }

  lastWiFiAttemptAt = millis();

  Serial.println("[WiFi] Reconnecting...");
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  return false;
}

void checkHealth() {
  String response;
  int code = httpRequest("GET", "/api/iot/health", "", response);

  if (code == 200) {
    Serial.println("[Health] OK");
  } else {
    Serial.print("[Health] Failed: ");
    Serial.println(code);
  }
}

bool openGate() {
  if (!gateIsOpen) {
    gateServo.write(SERVO_OPEN_ANGLE);
    gateIsOpen = true;
    beep(2000, 150);
    Serial.println("[Gate] OPEN");
  }

  gateOpenedAt = millis();
  return true;
}

void closeGate() {
  if (!gateIsOpen) {
    return;
  }

  gateServo.write(SERVO_CLOSED_ANGLE);
  gateIsOpen = false;
  beep(1000, 100);
  Serial.println("[Gate] CLOSED");
}

void updateGate() {
  if (gateIsOpen && millis() - gateOpenedAt >= GATE_OPEN_MS) {
    closeGate();
  }
}

bool ackGateCommand(int commandId, const char *status) {
  String body = "{\"command_id\":" + String(commandId) +
                ",\"status\":\"" + String(status) + "\"}";

  for (int attempt = 1; attempt <= 3; attempt++) {
    String response;
    int code = httpRequest("POST", "/api/iot/gate/ack", body, response);

    if (code == 200) {
      return true;
    }

    delay(250);
  }

  Serial.print("[Gate] ACK failed for command ");
  Serial.println(commandId);
  return false;
}

void pollGateCommand() {
  String response;
  String path = "/api/iot/gate/command?device_id=" + String(DEVICE_ID);
  int code = httpRequest("GET", path, "", response);

  if (code != 200) {
    return;
  }

#if ARDUINOJSON_VERSION_MAJOR >= 7
  JsonDocument doc;
#else
  DynamicJsonDocument doc(4096);
#endif

  DeserializationError error = deserializeJson(doc, response);

  if (error) {
    Serial.print("[Gate] JSON error: ");
    Serial.println(error.c_str());
    return;
  }

  JsonVariant command = doc["command"];

  if (command.isNull()) {
    return;
  }

  const char *name = command["command"] | "";
  int commandId = command["id"] | 0;

  if (commandId <= 0) {
    return;
  }

  Serial.print("[Gate] Command: ");
  Serial.println(name);

  if (strcmp(name, "OPEN_GATE") == 0) {
    openGate();
    ackGateCommand(commandId, "ACKED");
  } else {
    ackGateCommand(commandId, "FAILED");
  }
}

bool readSensor(int pin) {
  int value = digitalRead(pin);

  if (SENSOR_ACTIVE_LOW) {
    return value == LOW;
  }

  return value == HIGH;
}

bool sensorStateChanged(const bool *state) {
  if (!sensorStateValid) {
    return true;
  }

  for (int i = 0; i < 4; i++) {
    if (sensorState[i] != state[i]) {
      return true;
    }
  }

  return false;
}

String buildSensorPayload(const bool *state) {
  String body = "{\"slots\":{";

  for (int i = 0; i < 4; i++) {
    if (i > 0) {
      body += ",";
    }

    body += "\"";
    body += sensorNames[i];
    body += "\":";
    body += state[i] ? "true" : "false";
  }

  body += "}}";
  return body;
}

bool postSensors(bool force) {
  bool current[4];

  for (int i = 0; i < 4; i++) {
    current[i] = readSensor(sensorPins[i]);
  }

  bool changed = sensorStateChanged(current);
  bool heartbeatDue =
    (millis() - lastSensorPostAt >= SENSOR_FORCE_INTERVAL_MS);

  if (!force && !changed && !heartbeatDue) {
    return true;
  }

  if (!force &&
      millis() - lastSensorAttemptAt < SENSOR_POST_INTERVAL_MS) {
    return false;
  }

  lastSensorAttemptAt = millis();

  String response;
  String body = buildSensorPayload(current);
  int code = httpRequest("POST", "/api/iot/sensors", body, response);

  if (code != 200) {
    Serial.print("[Sensors] Post failed: ");
    Serial.println(code);
    return false;
  }

  for (int i = 0; i < 4; i++) {
    sensorState[i] = current[i];
  }

  sensorStateValid = true;
  lastSensorPostAt = millis();

  Serial.print("[Sensors] ");
  Serial.println(body);

  return true;
}

#if ENABLE_RFID
void setupRfid() {
  SPI.begin(RFID_SCK_PIN, RFID_MISO_PIN, RFID_MOSI_PIN, RFID_SS_PIN);
  rfid.PCD_Init();

  byte version = rfid.PCD_ReadRegister(MFRC522::VersionReg);

  Serial.print("[RFID] Version: 0x");
  Serial.println(version, HEX);

  if (version == 0x00 || version == 0xFF) {
    Serial.println("[RFID] Reader not detected");
  }
}

String readRfidUid() {
  String uid = "";

  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) {
      uid += "0";
    }

    uid += String(rfid.uid.uidByte[i], HEX);

    if (i + 1 < rfid.uid.size) {
      uid += " ";
    }
  }

  uid.toUpperCase();
  return uid;
}

void authorizeRfid(const String &uid) {
  String body = "{\"uid\":\"" + uid + "\",\"device_id\":\"" +
                String(DEVICE_ID) + "\"}";
  String response;
  int code = httpRequest("POST", "/api/iot/rfid/authorize", body, response);

  if (code < 0) {
    return;
  }

#if ARDUINOJSON_VERSION_MAJOR >= 7
  JsonDocument doc;
#else
  DynamicJsonDocument doc(2048);
#endif

  DeserializationError error = deserializeJson(doc, response);

  if (error) {
    Serial.print("[RFID] JSON error: ");
    Serial.println(error.c_str());
    return;
  }

  bool granted = doc["access_granted"] | false;
  const char *operation = doc["operation"] | "ENTRY";
  const char *message = doc["message"] | "";
  const char *paymentUrl = doc["payment_url"] | "";
  int gateCommandId = doc["gate_command_id"] | 0;

  Serial.print("[RFID] UID ");
  Serial.print(uid);
  Serial.print(" [");
  Serial.print(operation);
  Serial.print("]");
  Serial.print(" -> ");
  Serial.println(message);

  if (!granted && paymentUrl[0] != '\0') {
    Serial.print("[RFID] Payment URL: ");
    Serial.println(paymentUrl);
  }

  if (granted) {
    openGate();

    if (gateCommandId > 0) {
      ackGateCommand(gateCommandId, "ACKED");
    }
  }
}

void pollRfid() {
  if (millis() - lastRfidPollAt < RFID_POLL_INTERVAL_MS) {
    return;
  }

  lastRfidPollAt = millis();

  if (!rfid.PICC_IsNewCardPresent()) {
    return;
  }

  if (!rfid.PICC_ReadCardSerial()) {
    return;
  }

  String uid = readRfidUid();

  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();

  if (uid == lastRfidUid && millis() - lastRfidAt < RFID_DEBOUNCE_MS) {
    return;
  }

  lastRfidUid = uid;
  lastRfidAt = millis();

  authorizeRfid(uid);
}
#else
void setupRfid() {}
void pollRfid() {}
#endif

void handleSerial() {
  while (Serial.available() > 0) {
    char command = Serial.read();

    switch (command) {
      case 'o':
        openGate();
        break;
      case 'c':
        closeGate();
        break;
      case 's':
        postSensors(true);
        break;
      case 'p':
        pollGateCommand();
        break;
      case 'h':
        checkHealth();
        break;
      case '\r':
      case '\n':
        break;
      default:
        Serial.println(
          "[Serial] Commands: o=open c=close s=sensors p=poll h=health"
        );
        break;
    }
  }
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(500);

  pinMode(STATUS_LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, LOW);

  gateServo.setPeriodHertz(50);
  gateServo.attach(SERVO_PIN, SERVO_MIN_PULSE_US, SERVO_MAX_PULSE_US);
  gateServo.write(SERVO_CLOSED_ANGLE);

  for (int i = 0; i < 4; i++) {
    pinMode(sensorPins[i], SENSOR_USE_PULLUP ? INPUT_PULLUP : INPUT);
  }

  setupRfid();

  Serial.println();
  Serial.println("SmartPark AI gate controller");
  Serial.print("Device ID: ");
  Serial.println(DEVICE_ID);

  connectWiFi();

  if (WiFi.status() == WL_CONNECTED) {
    checkHealth();
    postSensors(true);
    pollGateCommand();
  }

  lastGatePollAt = millis();
  lastHealthCheckAt = millis();
}

void loop() {
  ensureWiFi();
  updateGate();
  handleSerial();

  if (WiFi.status() == WL_CONNECTED) {
    if (millis() - lastGatePollAt >= GATE_POLL_INTERVAL_MS) {
      lastGatePollAt = millis();
      pollGateCommand();
    }

    postSensors(false);

    if (millis() - lastHealthCheckAt >= HEALTH_CHECK_INTERVAL_MS) {
      lastHealthCheckAt = millis();
      checkHealth();
    }

    pollRfid();
  }

  delay(10);
}
