// Test 3: the light chain (9 pixels).
// Needs the "Adafruit NeoPixel" library (Library Manager).
// Wiring: pixel 5 V and GND from the 5 V adapter rails (not the laptop),
// DATA from GPIO 13 through the 330 ohm resistor into the pixel's DIN (arrow side),
// 1000 uF capacitor across 5 V and GND near the first pixel, all grounds joined.
// Start with 2-3 pixels, then all 9.
//
// What it does, over and over:
//  1. All pixels RED, then GREEN, then BLUE (2 s each). If the colours come out
//     swapped (for example "red" shows green), change PIXEL_ORDER below to NEO_RGB.
//  2. One pixel at a time, white, with its number in the Serial Monitor.
//     The first pixel that stays dark (and all after it) points at a bad joint
//     or a pixel wired the wrong way round (follow the arrows).
//  3. The demo colours: bays green, gate light amber, for 3 s.

#include <Adafruit_NeoPixel.h>

const int PIXEL_PIN = 13;
const int PIXEL_COUNT = 9;                       // 0-3 = A1..A4, 4 = gate light, 5-8 = B4..B1 (as built, 16 Dec)
#define PIXEL_ORDER NEO_RGB                      // our WS2811 bullet string is RGB (found in test 3, 14 Dec)

Adafruit_NeoPixel strip(PIXEL_COUNT, PIXEL_PIN, PIXEL_ORDER + NEO_KHZ800);
const char* LABEL[] = {"A1", "A2", "A3", "A4", "gate", "B4", "B3", "B2", "B1"};

void fill(uint32_t c) { for (int i = 0; i < PIXEL_COUNT; i++) strip.setPixelColor(i, c); strip.show(); }

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nTest 3: pixels on GPIO 13");
  strip.begin();
  strip.setBrightness(40);                       // low brightness keeps the current small
  strip.show();
}

void loop() {
  Serial.println("All RED");   fill(strip.Color(255, 0, 0)); delay(2000);
  Serial.println("All GREEN"); fill(strip.Color(0, 255, 0)); delay(2000);
  Serial.println("All BLUE");  fill(strip.Color(0, 0, 255)); delay(2000);

  for (int i = 0; i < PIXEL_COUNT; i++) {
    strip.clear();
    strip.setPixelColor(i, strip.Color(255, 255, 255));
    strip.show();
    Serial.printf("Pixel %d (%s) should be white\n", i, LABEL[i]);
    delay(700);
  }

  Serial.println("Demo: bays green, gate amber");
  fill(strip.Color(0, 255, 0));
  strip.setPixelColor(4, strip.Color(255, 120, 0));
  strip.show();
  delay(3000);
}
