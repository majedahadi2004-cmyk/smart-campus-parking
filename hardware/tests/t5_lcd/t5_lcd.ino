// Test 5: the 16x2 LCD with its I2C backpack.
// Needs the "LiquidCrystal I2C" library by Frank de Brabander (Library Manager).
// Wiring through the level shifter (HW-024):
//   HV = 5 V, LV = 3.3 V, both GNDs to GND.
//   LCD SDA -> HV1, LV1 -> GPIO 8.   LCD SCL -> HV2, LV2 -> GPIO 9.
//   LCD VCC -> 5 V, LCD GND -> GND.
//
// It first scans the I2C bus and prints every address it finds (usually 0x27 or 0x3F),
// then shows text on the LCD at the first address found.
// Nothing found: check SDA/SCL are not swapped and the level shifter has both 5 V and 3.3 V.
// Backlight on but no text: turn the blue contrast screw on the backpack slowly.

#include <Wire.h>
#include <LiquidCrystal_I2C.h>

const int SDA_PIN = 8, SCL_PIN = 9;
LiquidCrystal_I2C* lcd = nullptr;

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nTest 5: I2C scan on SDA 8 / SCL 9");
  Wire.begin(SDA_PIN, SCL_PIN);

  uint8_t found = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      Serial.printf("  found device at 0x%02X\n", a);
      if (!found) found = a;
    }
  }
  if (!found) { Serial.println("  nothing found: check the wiring (see the top of this file)"); return; }

  lcd = new LiquidCrystal_I2C(found, 16, 2);
  lcd->init();
  lcd->backlight();
  lcd->setCursor(0, 0); lcd->print("A: 4 free");
  lcd->setCursor(0, 1); lcd->print("B: 4 free");
  Serial.printf("LCD started at 0x%02X: it should say \"A: 4 free / B: 4 free\"\n", found);
}

void loop() {
  if (!lcd) return;
  static int n = 0;
  lcd->setCursor(12, 1);
  lcd->printf("%4d", n++ % 10000);               // a counter in the corner shows it keeps updating
  delay(500);
}
