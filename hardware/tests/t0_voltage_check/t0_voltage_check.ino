// Voltage check without a multimeter: the ESP32 reads a breadboard row.
// Two equal resistors (330 ohm + 330 ohm) halve the voltage so it is safe
// for the pin (even 5 V becomes 2.5 V):
//
//   row to test ---[330]---+---[330]--- GND row
//                          |
//                       GPIO 10
//
// The GND row must be joined to an ESP32 GND pin.
// Prints the row's voltage every second.
// Regulator OK: about 3.2-3.4 V.  About 5 V or 0 V: the legs are wrong.

const int SENSE_PIN = 10;   // ADC1 pin, free in our pin plan

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nVoltage check on GPIO 10 (through a 2:1 divider)");
  analogSetPinAttenuation(SENSE_PIN, ADC_11db);   // reads up to about 3.1 V at the pin
}

void loop() {
  long mv = 0;
  for (int i = 0; i < 20; i++) mv += analogReadMilliVolts(SENSE_PIN);
  mv /= 20;
  float row = mv * 2 / 1000.0;                   // undo the divider
  const char* verdict = row > 3.0 && row < 3.6 ? "OK, this is 3.3 V"
                      : row > 4.2              ? "about 5 V: regulator legs are WRONG"
                      : row < 0.5              ? "about 0 V: no output, check the legs"
                      :                          "unexpected, tell Claude";
  Serial.printf("Row = %.2f V  -> %s\n", row, verdict);
  delay(1000);
}
