// Test 6: everything together on the 5 V adapter (no Wi-Fi, no gate service yet).
// Needs "Adafruit NeoPixel" and "LiquidCrystal I2C" (Frank de Brabander).
// Uses the full pin plan from hardware/model/README.md.
//
// What it does:
//  - Each bay light: green = free, red = taken (sensor steady for 1 s).
//  - LCD: no plate. Idle: total free spaces. Car checked: APPROVED / DENIED,
//    back to the count when the car has gone.
//  - Entry beam blocked: gate light amber, then after 1 s it pretends the plate
//    was allowed: gate light green, barrier up. Barrier goes down 2 s after the
//    entry beam is clear again. (The real version will ask the gate service.)
//  - Exit beam: printed in the Serial Monitor only.
//
// Pass: moving the barrier with all the lights on never restarts the board.
// At every start it prints why it started; "BROWNOUT" means the 5 V dipped:
// check the 1000 uF capacitor, the shared GND and that the adapter (not the laptop) feeds 5 V.

#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include <LiquidCrystal_I2C.h>
#include <esp_system.h>

// ---- pins (ESP32-S3-N16R8) ----
const int BAY_PINS[8] = {4, 5, 6, 7, 15, 16, 17, 18};    // A1..A4, B1..B4
const char* BAY_NAMES[8] = {"A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"};
const int BAY_PIXEL[8] = {0, 1, 2, 3, 8, 7, 6, 5};       // chain as built (16 Dec): A1..A4, gate, B4..B1
const int ENTRY_PIN = 2, EXIT_PIN = 1, SERVO_PIN = 12, PIXEL_PIN = 13, SDA_PIN = 8, SCL_PIN = 9;
const int GATE_PIXEL = 4;

// ---- settings to adjust after tests 3-5 ----
#define PIXEL_ORDER NEO_RGB          // our bullet string is RGB (test 3, 14 Dec)
const uint8_t LCD_ADDR = 0x27;       // the address test 5 found (0x27 or 0x3F)
const int DOWN_ANGLE = 90, UP_ANGLE = 0;   // from test 4 (17 Dec): 90 = flat across the lane, 0 = up
const unsigned long STEADY_MS = 1000;

Adafruit_NeoPixel strip(9, PIXEL_PIN, PIXEL_ORDER + NEO_KHZ800);
LiquidCrystal_I2C lcd(LCD_ADDR, 16, 2);

const uint32_t GREEN = Adafruit_NeoPixel::Color(0, 255, 0), RED = Adafruit_NeoPixel::Color(255, 0, 0),
               AMBER = Adafruit_NeoPixel::Color(255, 120, 0);

struct Input { int pin; bool raw, stable; unsigned long since; };
Input bays[8], entryBeam, exitBeam;

// a sensor reads LOW when something is in front; "stable" only changes after STEADY_MS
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

// idle screen: total free spaces in both lots
void showCounts() {
  int freeAll = 0;
  for (int i = 0; i < 8; i++) if (!bays[i].stable) freeAll++;
  lcd.setCursor(0, 0); lcd.print("  FREE SPACES   ");
  lcd.setCursor(0, 1); lcd.printf("     %d of 8     ", freeAll);
}

// decision screen while a car is at the gate (no plate shown)
void showDecision(bool approved) {
  lcd.setCursor(0, 0); lcd.print(approved ? "    APPROVED    " : "     DENIED     ");
  lcd.setCursor(0, 1); lcd.print(approved ? "  Please enter  " : "                ");
}

enum GateState { CLOSED, CHECKING, OPEN, CLOSING } gate = CLOSED;
unsigned long gateSince = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.printf("\nTest 6: all together. Started because: %s\n", resetReason());

  for (int i = 0; i < 8; i++) { pinMode(BAY_PINS[i], INPUT_PULLUP); bays[i] = {BAY_PINS[i], false, false, 0}; }
  pinMode(ENTRY_PIN, INPUT_PULLUP); entryBeam = {ENTRY_PIN, false, false, 0};
  pinMode(EXIT_PIN, INPUT_PULLUP);  exitBeam = {EXIT_PIN, false, false, 0};

  strip.begin(); strip.setBrightness(40);
  for (int i = 0; i < 8; i++) strip.setPixelColor(BAY_PIXEL[i], GREEN);
  strip.setPixelColor(GATE_PIXEL, RED);
  strip.show();

  Wire.begin(SDA_PIN, SCL_PIN);
  lcd.init(); lcd.backlight();
  showCounts();

  ledcAttach(SERVO_PIN, 50, 14);
  servoTo(DOWN_ANGLE);
}

void loop() {
  bool countsChanged = false;
  for (int i = 0; i < 8; i++) {
    if (update(bays[i], STEADY_MS)) {
      strip.setPixelColor(BAY_PIXEL[i], bays[i].stable ? RED : GREEN);
      Serial.printf("Bay %s %s\n", BAY_NAMES[i], bays[i].stable ? "taken" : "free");
      countsChanged = true;
    }
  }
  if (countsChanged) { strip.show(); if (gate == CLOSED) showCounts(); }

  update(entryBeam, 200);
  if (update(exitBeam, 200) && exitBeam.stable) Serial.println("Car at the exit beam");

  switch (gate) {
    case CLOSED:
      if (entryBeam.stable) {
        gate = CHECKING; gateSince = millis();
        strip.setPixelColor(GATE_PIXEL, AMBER); strip.show();
        Serial.println("Car at the gate: checking (pretend)");
      }
      break;
    case CHECKING:
      if (millis() - gateSince > 1000) {
        gate = OPEN;
        strip.setPixelColor(GATE_PIXEL, GREEN); strip.show();
        servoTo(UP_ANGLE);
        showDecision(true);
        Serial.println("Allowed (pretend): barrier up");
      }
      break;
    case OPEN:
      if (!entryBeam.stable) { gate = CLOSING; gateSince = millis(); }
      break;
    case CLOSING:
      if (entryBeam.stable) gate = OPEN;
      else if (millis() - gateSince > 2000) {
        gate = CLOSED;
        servoTo(DOWN_ANGLE);
        strip.setPixelColor(GATE_PIXEL, RED); strip.show();
        showCounts();
        Serial.println("Car passed: barrier down");
      }
      break;
  }
  delay(10);
}
