# Hardware test sketches (ESP32-S3)

Test every part loose on the breadboard **before gluing anything**, in this order. Each test builds on the one before. Pins are the ESP32-S3 plan in `hardware/model/README.md` and `hardware/model/wiring.md`.

## Arduino IDE setup (once)

1. **Board:** Tools > Board > esp32 > **ESP32S3 Dev Module**.
2. Tools settings:
   - USB CDC On Boot: **Enabled** (otherwise the Serial Monitor shows nothing).
   - Flash Size: **16MB**.
   - PSRAM: **OPI PSRAM**.
3. **Port:** plug the USB-C cable into the port marked **USB** (if the board has two, the other is **COM/UART** and also works with CDC On Boot disabled). Pick the new COM port under Tools > Port.
4. **Libraries** (Sketch > Include Library > Manage Libraries), for tests 3, 5 and 6:
   - **Adafruit NeoPixel**
   - **LiquidCrystal I2C** by Frank de Brabander (already installed on 13 Dec). Its "claims to run on avr" warning is harmless: it works on the ESP32.
5. Serial Monitor at **115200** baud.

Upload trouble: hold **BOOT**, press and release **RST**, release **BOOT**, then upload again.

**Power rule:** the servo and the lights get 5 V from the adapter rails, never from the laptop. While the USB cable is plugged in, unplug the ESP32-S3's 5V pin wire from the 5 V rail. Join all grounds.

## The tests

| # | Sketch | Wire | Pass when |
|---|---|---|---|
| 1 | `t1_blink` | USB cable only | Serial Monitor shows the chip info (16 MB flash, about 8000 KB PSRAM) and "tick"; the board's RGB light blinks green |
| 2 | `t2_ir_sensors` | One sensor: VCC to 3.3 V, GND, OUT to GPIO 4. Then the rest (pins in the sketch) | A finger or car 2–5 cm in front shows TAKEN. Turn the blue screw to set the distance |
| 3 | `t3_pixels` | Pixels on the 5 V rail, DATA from GPIO 13 via 330 ohm, 1000 uF across 5 V/GND | Red, green, blue in the right order; each pixel lights white in turn. Wrong colours: change `NEO_GRB` to `NEO_RGB` |
| 4 | `t4_servo` | Servo red to 5 V rail, brown to GND, signal to GPIO 12 | It swings. Type angles to find "arm flat" and "arm up"; write them down |
| 5 | `t5_lcd` | LCD via the level shifter: SDA to GPIO 8, SCL to GPIO 9 (HV 5 V, LV 3.3 V) | It prints the address (0x27 or 0x3F) and the LCD says "A: 4 free / B: 4 free". Blank: turn the contrast screw |
| 6 | `t6_all_together` | Everything, on the 5 V adapter | Bay lights follow the sensors, LCD counts change, a car at the entry beam lifts the barrier. Never prints "BROWNOUT" |
| 7 | `hardware/gate_camera` | ESP32-CAM on its MB board, micro-USB | It joins the same Wi-Fi (phone hotspot) and `/capture` returns a photo (see `hardware/ESP32_CAM_SETUP.md`) |

Before test 6, put your results into the settings block at the top of `t6_all_together.ino`: pixel colour order, LCD address, servo angles.

## Write down for the real firmware

- Pixel colour order (GRB or RGB):
- LCD address:
- Servo angle arm down / arm up:
- Sensor distance setting that works with the 1:64 cars:
- Anything that didn't work:

Then dry-fit on the printed pieces (sensor distance, the camera's view of the stop line with `plate_test_sheet.pdf`, wire lengths) before gluing.
