// Test 3b: find which light is which (pixel map).
// Same wiring as test 3: DATA from GPIO 13 through the 330 ohm resistor.
//
// Lights ONE pixel at a time in white, 3 s each, and prints its number.
// Pixel 0 is the one nearest the input end (the end with the 2 extra wires).
// Type a number (0-8) in the Serial Monitor and press Enter to hold that one.
// Type "a" and Enter to go back to stepping through them.
//
// Order as built (16 Dec): 0-3 = A1, A2, A3, A4; 4 = gate light; 5-8 = B4, B3, B2, B1.
// Write down where each number really is; if it differs, tell Claude and the
// order in the firmware gets changed (no need to rewire).

#include <Adafruit_NeoPixel.h>

const int PIXEL_PIN = 13;
const int PIXEL_COUNT = 9;
#define PIXEL_ORDER NEO_RGB                      // our bullet string is RGB (test 3, 14 Dec)

Adafruit_NeoPixel strip(PIXEL_COUNT, PIXEL_PIN, PIXEL_ORDER + NEO_KHZ800);
const char* PLANNED[] = {"A1", "A2", "A3", "A4", "gate", "B4", "B3", "B2", "B1"};

int current = 0;
bool stepping = true;
unsigned long lastStep = 0;

void showOnly(int i) {
  strip.clear();
  strip.setPixelColor(i, strip.Color(255, 255, 255));
  strip.show();
  Serial.printf("Pixel %d lit (planned: %s)\n", i, PLANNED[i]);
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nTest 3b: pixel map. Type 0-8 to hold one, 'a' to step again.");
  strip.begin();
  strip.setBrightness(40);
  showOnly(current);
  lastStep = millis();
}

void loop() {
  if (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    if (s == "a") { stepping = true; Serial.println("Stepping again"); }
    else if (s.length() > 0 && isDigit(s[0])) {
      int n = s.toInt();
      if (n >= 0 && n < PIXEL_COUNT) { stepping = false; current = n; showOnly(current); }
    }
  }
  if (stepping && millis() - lastStep >= 3000) {
    current = (current + 1) % PIXEL_COUNT;
    showOnly(current);
    lastStep = millis();
  }
}
