// Test 2: IR obstacle sensors (FC-51 type).
// Wire one sensor first: VCC to 3.3 V, GND to GND, OUT to GPIO 4 (bay A1).
// Then add the others one by one. Unplugged pins read "free".
// Pass: putting a car (or your finger) 2-5 cm in front flips the line to TAKEN,
// and the sensor's own small LED lights. Turn the blue screw to set the distance.

const char* NAMES[] = {"A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4", "ENTRY", "EXIT"};
const int PINS[]    = {4, 5, 6, 7, 15, 16, 17, 18, 2, 1};   // entry 2, exit 1 (as wired, 16 Dec)
const int COUNT = 10;
int last[COUNT];

void printAll() {
  for (int i = 0; i < COUNT; i++) {
    Serial.printf("%s(%d)=%s  ", NAMES[i], PINS[i], last[i] == LOW ? "TAKEN" : "free");
  }
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nTest 2: IR sensors. LOW = something in front.");
  for (int i = 0; i < COUNT; i++) {
    pinMode(PINS[i], INPUT_PULLUP);              // FC-51 has its own pull-up; this keeps unplugged pins steady
    last[i] = digitalRead(PINS[i]);
  }
  printAll();
}

void loop() {
  bool changed = false;
  for (int i = 0; i < COUNT; i++) {
    int v = digitalRead(PINS[i]);
    if (v != last[i]) { last[i] = v; changed = true; }
  }
  if (changed) printAll();
  delay(50);
}
