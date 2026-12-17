// Test 4: the barrier servo (SG90). No library needed.
// Wiring: servo red to the 5 V adapter rail (never the laptop's 5 V), brown/black
// to GND, orange/yellow signal to GPIO 12. ESP32 GND joined to the same GND.
//
// It swings between DOWN_ANGLE and UP_ANGLE every 2 s.
// Type an angle (0-180) in the Serial Monitor and press Enter to hold it there,
// so you can find the angles where the arm is flat across the lane and fully up.
// Type "s" to go back to swinging. Write the two angles down for the final code.

const int SERVO_PIN = 12;
int DOWN_ANGLE = 90;                             // found in test 4 (17 Dec)
int UP_ANGLE = 0;
bool swinging = true;

void moveTo(int angle) {
  angle = constrain(angle, 0, 180);
  int us = map(angle, 0, 180, 500, 2400);        // SG90 pulse width range
  ledcWrite(SERVO_PIN, (uint32_t)us * 16383 / 20000);   // 50 Hz = 20 ms period, 14-bit duty
  Serial.printf("angle %d (%d us)\n", angle, us);
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nTest 4: servo on GPIO 12. Type an angle, or s to swing.");
  ledcAttach(SERVO_PIN, 50, 14);
  moveTo(DOWN_ANGLE);
}

void loop() {
  if (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    if (s == "s") { swinging = true; Serial.println("swinging"); }
    else if (s.length()) { swinging = false; moveTo(s.toInt()); }
  }
  if (swinging) {
    static unsigned long t = 0;
    static bool up = false;
    if (millis() - t > 2000) { t = millis(); up = !up; moveTo(up ? UP_ANGLE : DOWN_ANGLE); }
  }
}
