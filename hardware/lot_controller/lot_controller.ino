// Lot controller for the physical model (ESP32-S3-N16R8).
// Needs "Adafruit NeoPixel" and "LiquidCrystal I2C" (Frank de Brabander).
// Settings that are private (Wi-Fi, service address, device key) are in
// wifi_secrets.h: copy wifi_secrets.example.h and fill it in.
//
// What it does:
//  - Bay sensors -> bay lights (green free, red taken) and the LCD's free-space count.
//    Works without Wi-Fi too. The bay lights run in their own task, so they
//    never wait for the gate service.
//  - Sends the count per lot to the gate service (POST /device/lots) when it
//    changes and every 30 s.
//  - Car at the entry beam: gate light amber, asks the gate service
//    (POST /device/gate/entry), which takes the ESP32-CAM photo, reads the plate
//    and applies the rules. The barrier opens ONLY on "allow".
//      allow          -> APPROVED, gate light green, barrier up until the car has passed;
//                        with lot rules the LCD says which lot to use ("Go to Lot B")
//      deny           -> DENIED, gate light red, barrier stays down
//      review/inspect -> PLEASE WAIT, gate light blinks amber, barrier stays down
//                        until security decides in the web app (GET /device/gate/{id}),
//                        even if the car leaves the beam
//      no answer      -> NO CONNECTION, barrier stays down
//    The LCD never shows the plate.
//  - A check started from the web app's Gate tab (snapshot from the PC) is shown
//    the same way: amber while checking, then the same result, and the barrier
//    opens on "allow" (GET /device/gate/signal, asked about once a second).
//    While a car waits on PLEASE WAIT, such a check is a retake for that car.
//  - Where an allowed car parked: the first bay that becomes taken within 60 s
//    of an "allow" is taken to be that car's, and its lot is saved on the gate
//    check (POST /device/gate/{id}/parked, shown in the web app's Activity).
//    A best guess: two cars close together can be swapped.
//  - Exit beam: printed in the Serial Monitor only (the bay sensors keep the counts right).
//
// Wiring and power: as in test 6 (hardware/tests), the setup that passed on 17 Dec.

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include <LiquidCrystal_I2C.h>
#include <esp_system.h>
#include "wifi_secrets.h"

// ---- pins (ESP32-S3-N16R8), as wired ----
const int BAY_PINS[8] = {4, 5, 6, 7, 15, 16, 17, 18};    // A1..A4, B1..B4
const char* BAY_NAMES[8] = {"A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"};
const int BAY_PIXEL[8] = {0, 1, 2, 3, 8, 7, 6, 5};       // light chain as built: A1..A4, gate, B4..B1
const int ENTRY_PIN = 2, EXIT_PIN = 1, SERVO_PIN = 12, PIXEL_PIN = 13, SDA_PIN = 8, SCL_PIN = 9;
const int GATE_PIXEL = 4;

// ---- settings found in the tests ----
#define PIXEL_ORDER NEO_RGB
const uint8_t LCD_ADDR = 0x27;
const int DOWN_ANGLE = 90, UP_ANGLE = 0;
const unsigned long BAY_STEADY_MS = 1000, BEAM_STEADY_MS = 300;
const char* LOT_NAMES[2] = {"Lot A", "Lot B"};             // as in the parking_lots table

// ---- timing ----
const unsigned long REPORT_EVERY_MS = 30000;   // send the counts at least this often
const unsigned long PASS_CLEAR_MS = 2000;      // barrier down this long after the car has passed
const unsigned long REVIEW_POLL_MS = 2000;     // ask about a review this often
const unsigned long SETTLE_MS = 1500;          // car must stay in the beam this long before the photo (lets it stop)
const unsigned long MESSAGE_MS = 4000;         // DENIED / NO CONNECTION stays at least this long
const unsigned long MIN_OPEN_MS = 5000;        // barrier stays up at least this long
const unsigned long SIGNAL_POLL_MS = 1000;     // ask about Gate tab checks this often
const unsigned long REMOTE_TIMEOUT_MS = 30000; // give up on a Gate tab check after this
const int ENTRY_TIMEOUT_MS = 20000;            // photo + plate reading can take a few seconds

Adafruit_NeoPixel strip(9, PIXEL_PIN, PIXEL_ORDER + NEO_KHZ800);
LiquidCrystal_I2C lcd(LCD_ADDR, 16, 2);
const uint32_t GREEN = Adafruit_NeoPixel::Color(0, 255, 0), RED = Adafruit_NeoPixel::Color(255, 0, 0),
               AMBER = Adafruit_NeoPixel::Color(255, 120, 0), OFF = 0;

struct Input { int pin; bool raw; volatile bool stable; unsigned long since; };   // stable: also read by the other task
Input bays[8], entryBeam, exitBeam;

// LOW = something in front; "stable" only changes after it has held for `steady` ms
bool update(Input& in, unsigned long steady) {
  bool now = digitalRead(in.pin) == LOW;
  if (now != in.raw) { in.raw = now; in.since = millis(); }
  if (in.raw != in.stable && millis() - in.since >= steady) { in.stable = in.raw; return true; }
  return false;
}

void servoTo(int angle) {
  int us = map(constrain(angle, 0, 180), 0, 180, 500, 2400);
  ledcWrite(SERVO_PIN, (uint32_t)us * 16383 / 20000);
}

// The gate (main loop) and the bays (their own task) share one light chain: one at a time.
SemaphoreHandle_t stripLock;

void setLight(int pixel, uint32_t c) {
  xSemaphoreTake(stripLock, portMAX_DELAY);
  strip.setPixelColor(pixel, c);
  strip.show();
  xSemaphoreGive(stripLock);
}

void setGateLight(uint32_t c) { setLight(GATE_PIXEL, c); }

// ---- bay sensors and lights: their own task, so a slow gate service never delays them ----

struct BayChange { int bay; bool taken; unsigned long at; };
QueueHandle_t bayChanges;    // read by the main loop for the LCD, the counts and the parked lot

void bayTask(void*) {
  for (;;) {
    for (int i = 0; i < 8; i++) {
      if (!update(bays[i], BAY_STEADY_MS)) continue;
      bool taken = bays[i].stable;
      setLight(BAY_PIXEL[i], taken ? RED : GREEN);
      BayChange change = {i, taken, millis()};
      xQueueSend(bayChanges, &change, 0);
      Serial.printf("Bay %s %s\n", BAY_NAMES[i], taken ? "taken" : "free");
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

void lcdLines(const char* top, const char* bottom) {
  char line[17];
  snprintf(line, sizeof line, "%-16s", top);    lcd.setCursor(0, 0); lcd.print(line);
  snprintf(line, sizeof line, "%-16s", bottom); lcd.setCursor(0, 1); lcd.print(line);
}

int occupied(int lot) {                          // 0 = Lot A, 1 = Lot B
  int n = 0;
  for (int i = lot * 4; i < lot * 4 + 4; i++) if (bays[i].stable) n++;
  return n;
}

void showCounts() {
  char bottom[17];
  int freeAll = 8 - occupied(0) - occupied(1);
  snprintf(bottom, sizeof bottom, "     %d of 8", freeAll);
  lcdLines("  FREE SPACES", bottom);
}

// ---- gate service calls ----

// A number in a small flat JSON answer, e.g. {"seq":3,...}; -1 if missing
long jsonNumber(const String& body, const char* key) {
  String find = String("\"") + key + "\":";
  int start = body.indexOf(find);
  if (start < 0) return -1;
  return body.substring(start + find.length()).toInt();
}

// The value of "key" in a small flat JSON answer, e.g. {"decision":"allow",...}
String jsonValue(const String& body, const char* key) {
  String find = String("\"") + key + "\":\"";
  int start = body.indexOf(find);
  if (start < 0) return "";
  start += find.length();
  int end = body.indexOf('"', start);
  return end < 0 ? "" : body.substring(start, end);
}

// Returns the HTTP status (negative = no connection) and the answer in `body`.
int callService(const char* method, const String& path, const String& json, String& body, int timeoutMs) {
  if (WiFi.status() != WL_CONNECTED) return -1;
  HTTPClient http;
  http.setConnectTimeout(1000);   // a missing service must not hold up the bay lights for long
  http.setTimeout(timeoutMs);
  if (!http.begin(String(SERVICE_URL) + path)) return -1;
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int code;
  if (strcmp(method, "GET") == 0) code = http.GET();
  else { http.addHeader("Content-Type", "application/json"); code = http.POST(json); }
  body = code > 0 ? http.getString() : "";
  http.end();
  return code;
}

int lastSent[2] = {-1, -1};
unsigned long lastReport = 0;

void reportLots(bool force) {
  int a = occupied(0), b = occupied(1);
  if (!force && a == lastSent[0] && b == lastSent[1]) return;
  String json = String("{\"lots\":[{\"name\":\"") + LOT_NAMES[0] + "\",\"occupied\":" + a +
                "},{\"name\":\"" + LOT_NAMES[1] + "\",\"occupied\":" + b + "}]}";
  String body;
  int code = callService("POST", "/device/lots", json, body, 5000);
  lastReport = millis();
  if (code == 200) { lastSent[0] = a; lastSent[1] = b; Serial.printf("Counts sent: A %d, B %d\n", a, b); }
  else Serial.printf("Counts not sent (HTTP %d) %s\n", code, body.c_str());
}

// ---- the gate ----

enum Gate { IDLE, SETTLING, OPEN, CLOSING, DENIED, WAITING, NO_LINK, REMOTE } gate = IDLE;
unsigned long gateSince = 0, lastPoll = 0, openedAt = 0, lastSignalPoll = 0;
long lastSeq = -1;          // the last Gate tab check seen (-1 = none yet, set at the first poll)
String reviewId;
String replacedId;             // check on PLEASE WAIT that a Gate tab retake is replacing
String parkId;                 // allowed gate check still waiting to see where the car parks
unsigned long parkSince = 0;
const unsigned long PARK_WINDOW_MS = 60000;

void toIdle() {
  replacedId = "";
  gate = IDLE;
  servoTo(DOWN_ANGLE);
  setGateLight(RED);
  showCounts();
}

void openBarrier(const String& lot = "") {
  gate = OPEN; gateSince = millis(); openedAt = millis();
  setGateLight(GREEN);
  servoTo(UP_ANGLE);
  String bottom = lot.length() ? "  Go to " + lot : String("  Please enter");
  lcdLines("    APPROVED", bottom.c_str());
  Serial.println("Barrier up");
}

void applyDecision(const String& decision, const String& eventId, const String& lot);

void checkCar() {
  setGateLight(AMBER);
  Serial.println("Car at the gate: asking the gate service...");
  String body;
  int code = callService("POST", "/device/gate/entry", "{}", body, ENTRY_TIMEOUT_MS);
  String decision = code == 200 ? jsonValue(body, "decision") : "";
  Serial.printf("Answer: HTTP %d, decision \"%s\"\n", code, decision.c_str());
  if (decision == "" && body.length()) Serial.println(body);
  applyDecision(decision, jsonValue(body, "gate_event_id"), jsonValue(body, "lot"));
}

// The same for a car at the beam and a check from the Gate tab.
void applyDecision(const String& decision, const String& eventId, const String& lot) {
  gateSince = millis();
  if (decision == "allow") {
    openBarrier(lot); parkId = eventId; parkSince = millis();
  } else if (decision == "deny") {
    gate = DENIED; setGateLight(RED); lcdLines("     DENIED", "");
  } else if (decision == "review" || decision == "inspect") {
    gate = WAITING; reviewId = eventId; lastPoll = millis();
    lcdLines("  PLEASE WAIT", " Security check");
  } else {
    gate = NO_LINK; setGateLight(RED); lcdLines(" NO CONNECTION", "  Gate closed");
  }
}

// Saves the lot an allowed car parked in on its gate check.
void reportParked(int lot) {
  String body;
  int code = callService("POST", "/device/gate/" + parkId + "/parked",
                         String("{\"lot\":\"") + LOT_NAMES[lot] + "\"}", body, 5000);
  Serial.printf("Car parked in %s: HTTP %d\n", LOT_NAMES[lot], code);
}

// A Gate tab check finished. If it was a retake for a car on PLEASE WAIT, the first
// check (unreadable plate) is removed from the review list by the service.
void remoteDecided(const String& body) {
  String decision = jsonValue(body, "decision");
  Serial.println("Gate tab check: " + decision);
  applyDecision(decision, jsonValue(body, "gate_event_id"), jsonValue(body, "lot"));
  if (replacedId.length()) {
    String answer;
    int code = callService("POST", "/device/gate/" + replacedId + "/replaced", "{}", answer, 5000);
    Serial.printf("First check replaced: HTTP %d %s\n", code, answer.c_str());
    replacedId = "";
  }
}

// Checks started from the web app's Gate tab. Returns true if one was started.
bool signalOffline = false;   // true = the last poll could not reach the service

bool pollSignal() {
  unsigned long now = millis();
  unsigned long wait = signalOffline ? 10000 : (gate == REMOTE ? 500 : SIGNAL_POLL_MS);
  if (now - lastSignalPoll < wait) return false;
  lastSignalPoll = now;
  String body;
  int code = callService("GET", "/device/gate/signal", "", body, 3000);
  if (code < 0) {                                   // service not reachable: try again in 10 s
    static unsigned long lastWarn = 0;
    if (now - lastWarn > 30000) { lastWarn = now; Serial.printf("Gate service not reachable at %s\n", SERVICE_URL); }
    signalOffline = true;
    return false;
  }
  signalOffline = false;
  if (code != 200) return false;
  long seq = jsonNumber(body, "seq");
  String state = jsonValue(body, "state");
  if (gate == IDLE || gate == WAITING) {   // WAITING: a retake from the Gate tab replaces the waiting check
    if (lastSeq < 0 || seq == lastSeq) { lastSeq = seq; return false; }   // first poll: only remember
    lastSeq = seq;                                                       // != also covers a service restart
    if (state == "checking") {
      if (gate == WAITING) { Serial.println("New photo from the Gate tab replaces the waiting check"); replacedId = reviewId; }
      gate = REMOTE; gateSince = now; setGateLight(AMBER); lcdLines("   CHECKING...", "");
      Serial.println("Gate tab check started: waiting for its result");
      return true;
    }
    if (state == "decided" && jsonNumber(body, "age_seconds") < 10) {   // finished between two polls
      if (gate == WAITING) replacedId = reviewId;
      remoteDecided(body);
      return true;
    }
    return false;
  }
  // gate == REMOTE
  if (seq != lastSeq) { lastSeq = seq; gateSince = now; return false; } // a newer check started: follow that one
  if (state == "decided") {
    remoteDecided(body);
  } else if (state == "failed") {
    Serial.println("Gate tab check failed");
    if (replacedId.length()) {                       // retake failed: back to waiting on the first check
      gate = WAITING; reviewId = replacedId; replacedId = ""; lastPoll = now;
      lcdLines("  PLEASE WAIT", " Security check");
    } else toIdle();
  }
  return false;
}

void runGate() {
  unsigned long now = millis();
  switch (gate) {
    case IDLE:
      if (entryBeam.stable) {                    // car arrived: amber, wait for it to stop
        gate = SETTLING; gateSince = now; setGateLight(AMBER);
        Serial.println("Car at the gate: waiting for it to stop...");
      }
      else if (WiFi.status() == WL_CONNECTED) pollSignal();
      break;
    case SETTLING:
      if (!entryBeam.stable) { Serial.println("Car moved away before the photo"); toIdle(); }
      else if (now - gateSince >= SETTLE_MS) checkCar();
      break;
    case REMOTE:                                 // a Gate tab check is running on the PC
      if (now - gateSince > REMOTE_TIMEOUT_MS) { Serial.println("Gate tab check: no result"); toIdle(); }
      else pollSignal();
      break;
    case OPEN:                                   // wait for the car to drive through
      if (!entryBeam.stable) { gate = CLOSING; gateSince = now; }
      break;
    case CLOSING:
      if (entryBeam.stable) gate = OPEN;
      else if (now - gateSince > PASS_CLEAR_MS && now - openedAt > MIN_OPEN_MS) { Serial.println("Car passed: barrier down"); toIdle(); }
      break;
    case DENIED:
    case NO_LINK:                                // stays until the car has left the beam
      if (!entryBeam.stable && now - gateSince > MESSAGE_MS) toIdle();
      break;
    case WAITING:
      // Stays here (PLEASE WAIT, blinking amber, barrier down) until security decides,
      // even if the car moves out of the beam, or until a new photo is taken from the
      // web app's Gate tab (e.g. the first photo was unreadable): that result applies.
      setGateLight((now / 500) % 2 ? AMBER : OFF);
      if (pollSignal()) break;
      if (now - lastPoll > REVIEW_POLL_MS) {
        lastPoll = now;
        String body;
        if (callService("GET", "/device/gate/" + reviewId, "", body, 5000) == 200) {
          String status = jsonValue(body, "status");
          if (status == "allow") { Serial.println("Security allowed the car"); openBarrier(); parkId = reviewId; parkSince = millis(); }
          else if (status == "deny") { Serial.println("Security denied the car"); gate = DENIED; gateSince = now; setGateLight(RED); lcdLines("     DENIED", ""); }
          else if (status == "gone") { Serial.println("The gate check was deleted: gate back to normal"); toIdle(); }
        }
      }
      break;
  }
}

// ---- start and loop ----

const char* resetReason() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "power on";
    case ESP_RST_BROWNOUT: return "BROWNOUT (5 V dipped)";
    case ESP_RST_SW: return "software restart";
    case ESP_RST_PANIC: return "crash";
    case ESP_RST_USB: return "USB reset (upload)";
    default: return "other";
  }
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.printf("\nLot controller. Started because: %s\n", resetReason());

  for (int i = 0; i < 8; i++) { pinMode(BAY_PINS[i], INPUT_PULLUP); bays[i] = {BAY_PINS[i], false, false, 0}; }
  pinMode(ENTRY_PIN, INPUT_PULLUP); entryBeam = {ENTRY_PIN, false, false, 0};
  pinMode(EXIT_PIN, INPUT_PULLUP);  exitBeam = {EXIT_PIN, false, false, 0};

  strip.begin(); strip.setBrightness(40);
  for (int i = 0; i < 8; i++) strip.setPixelColor(BAY_PIXEL[i], GREEN);
  strip.setPixelColor(GATE_PIXEL, RED);
  strip.show();
  stripLock = xSemaphoreCreateMutex();
  bayChanges = xQueueCreate(32, sizeof(BayChange));
  xTaskCreatePinnedToCore(bayTask, "bays", 4096, nullptr, 2, nullptr, 1);   // from here on, change lights only with setLight()

  Wire.begin(SDA_PIN, SCL_PIN);
  lcd.init(); lcd.backlight();
  lcdLines("Smart Campus", "Connecting...");

  ledcAttach(SERVO_PIN, 50, 14);
  servoTo(DOWN_ANGLE);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) delay(250);
  if (WiFi.status() == WL_CONNECTED) Serial.printf("Wi-Fi connected, IP %s\n", WiFi.localIP().toString().c_str());
  else Serial.println("Wi-Fi not connected yet: the bays still work, the gate stays closed until it connects");
  showCounts();
}

bool wasOnline = false;

void loop() {
  bool changed = false;
  int parkedLot = -1;
  BayChange change;
  while (xQueueReceive(bayChanges, &change, 0) == pdTRUE) {
    changed = true;
    // An allowed car just parked. A bay taken before the "allow" (while the plate was
    // being checked) belongs to another car.
    if (change.taken && parkId.length() && parkedLot < 0 && (long)(change.at - parkSince) >= 0) {
      if (change.at - parkSince < PARK_WINDOW_MS) parkedLot = change.bay < 4 ? 0 : 1;
      else parkId = "";
    }
  }
  if (changed && gate == IDLE) showCounts();
  if (parkedLot >= 0) { reportParked(parkedLot); parkId = ""; }

  update(entryBeam, BEAM_STEADY_MS);
  if (update(exitBeam, BEAM_STEADY_MS) && exitBeam.stable) Serial.println("Car at the exit beam");

  bool online = WiFi.status() == WL_CONNECTED;
  if (online != wasOnline) {
    wasOnline = online;
    Serial.println(online ? "Wi-Fi connected" : "Wi-Fi lost");
    if (online) reportLots(true);
  }
  if (online && (changed || millis() - lastReport > REPORT_EVERY_MS)) reportLots(millis() - lastReport > REPORT_EVERY_MS);

  runGate();
  delay(10);
}
