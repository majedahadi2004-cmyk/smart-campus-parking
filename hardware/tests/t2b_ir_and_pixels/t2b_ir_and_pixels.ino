// Test 2b: IR sensors and lights together (no servo, no LCD).
// Wiring: the IR sensors as in test 2, the lights as in test 3b
// (red 3V3, white GND, green through the 330 ohm resistor to GPIO 13).
//
// What it does:
//  - Each bay light: green = free, red = taken (sensor steady for 0.5 s).
//  - Gate light: amber while the ENTRY sensor sees something, else red.
//  - Every change is printed in the Serial Monitor, for example
//    "A2 (GPIO 5) TAKEN -> pixel 2".
//
// Pass: putting a car in a bay turns THAT bay's light red, and only that one.
// If a different light changes, note "sensor A2 lit pixel X" and tell Claude:
// the order gets fixed in the firmware, no rewiring needed.

#include <Adafruit_NeoPixel.h>

const char* NAMES[8]   = {"A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"};
const int BAY_PINS[8]  = {4, 5, 6, 7, 15, 16, 17, 18};
const int BAY_PIXEL[8] = {0, 1, 2, 3, 8, 7, 6, 5};   // chain as built (16 Dec): A1..A4, gate, B4..B1
const int ENTRY_PIN = 2, EXIT_PIN = 1;   // as wired (16 Dec)
const int GATE_PIXEL = 4, PIXEL_PIN = 13, PIXEL_COUNT = 9;
const unsigned long STEADY_MS = 500;

#define PIXEL_ORDER NEO_RGB                          // our bullet string is RGB (test 3, 14 Dec)
Adafruit_NeoPixel strip(PIXEL_COUNT, PIXEL_PIN, PIXEL_ORDER + NEO_KHZ800);
const uint32_t GREEN = Adafruit_NeoPixel::Color(0, 255, 0), RED = Adafruit_NeoPixel::Color(255, 0, 0),
               AMBER = Adafruit_NeoPixel::Color(255, 120, 0);

struct Input { int pin; bool raw, stable; unsigned long since; };
Input bays[8], entryBeam, exitBeam;

// LOW = something in front; "stable" only changes after it has held for STEADY_MS
bool update(Input& in) {
  bool now = digitalRead(in.pin) == LOW;
  if (now != in.raw) { in.raw = now; in.since = millis(); }
  if (in.raw != in.stable && millis() - in.since >= STEADY_MS) { in.stable = in.raw; return true; }
  return false;
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nTest 2b: IR sensors + lights. Put a car in each bay one by one.");

  for (int i = 0; i < 8; i++) {
    pinMode(BAY_PINS[i], INPUT_PULLUP);
    bays[i] = {BAY_PINS[i], false, false, 0};
  }
  pinMode(ENTRY_PIN, INPUT_PULLUP); entryBeam = {ENTRY_PIN, false, false, 0};
  pinMode(EXIT_PIN, INPUT_PULLUP);  exitBeam  = {EXIT_PIN, false, false, 0};

  strip.begin();
  strip.setBrightness(40);                           // low brightness: fine on 3V3 for this test
  for (int i = 0; i < 8; i++) strip.setPixelColor(BAY_PIXEL[i], GREEN);
  strip.setPixelColor(GATE_PIXEL, RED);
  strip.show();
}

void loop() {
  bool changed = false;
  for (int i = 0; i < 8; i++) {
    if (update(bays[i])) {
      strip.setPixelColor(BAY_PIXEL[i], bays[i].stable ? RED : GREEN);
      Serial.printf("%s (GPIO %d) %s -> pixel %d\n", NAMES[i], BAY_PINS[i],
                    bays[i].stable ? "TAKEN" : "free", BAY_PIXEL[i]);
      changed = true;
    }
  }
  if (update(entryBeam)) {
    strip.setPixelColor(GATE_PIXEL, entryBeam.stable ? AMBER : RED);
    Serial.printf("ENTRY (GPIO %d) %s -> gate pixel %d\n", ENTRY_PIN,
                  entryBeam.stable ? "car" : "clear", GATE_PIXEL);
    changed = true;
  }
  if (update(exitBeam)) {
    Serial.printf("EXIT (GPIO %d) %s\n", EXIT_PIN, exitBeam.stable ? "car" : "clear");
  }
  if (changed) strip.show();
  delay(10);
}
