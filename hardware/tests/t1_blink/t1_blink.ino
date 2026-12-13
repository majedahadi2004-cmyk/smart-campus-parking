// Test 1: the ESP32-S3 alone over USB (board, cable, Arduino IDE).
// Pass: the Serial Monitor (115200) shows the chip info and "tick" every second,
// and the board's own RGB light blinks green.

void setup() {
  Serial.begin(115200);
  delay(1500);                                   // give the USB serial port time to open
  Serial.println();
  Serial.println("Test 1: ESP32-S3 is alive");
  Serial.printf("Chip %s rev %d, %d cores\n", ESP.getChipModel(), ESP.getChipRevision(), ESP.getChipCores());
  Serial.printf("Flash %u MB, PSRAM %u KB\n", ESP.getFlashChipSize() / (1024 * 1024), ESP.getPsramSize() / 1024);
  Serial.println("Expect: flash 16 MB, PSRAM about 8000 KB. PSRAM 0 = set Tools > PSRAM to \"OPI PSRAM\".");
}

void loop() {
#ifdef RGB_BUILTIN
  rgbLedWrite(RGB_BUILTIN, 0, 40, 0);            // dim green
  delay(500);
  rgbLedWrite(RGB_BUILTIN, 0, 0, 0);
  delay(500);
#else
  delay(1000);
#endif
  Serial.println("tick");
}
