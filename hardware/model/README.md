# Model board: design and build plan

The physical model for the final demo: **8 bays (Lot A 4, Lot B 4)**, one gate with a camera and a servo barrier, a light on every bay, and a spaces display. 8 bays is within the 5–10 range; change `N` in `make_template.py` to get 5–10 (for example `N = 5` gives 10 bays).

## Files

| File | What it is |
|---|---|
| `template_full.pdf` | Whole board on one A2 sheet (594 x 420 mm). Print at a print shop at 100%. |
| `template_a4.pdf` | Same drawing on 9 A4 pages with 10 mm overlap, for a home printer. Print at 100% ("actual size", not "fit"), trim and tape. |
| `board.svg` | The drawing itself (for a laser cutter or for editing). |
| `make_template.py` | Draws all of the above. Run `python make_template.py`, then print the two HTML files to PDF with Edge (commands in the Task deliverable skill). |

Check the 100 mm scale bar with a ruler after printing.

## Scale and layout

- Cars: **1:64 die-cast** (Hot Wheels size, about 75 x 32 mm). Cheap and easy to find.
- Bay 55 x 95 mm, lanes 50 mm, aisle 150 mm.
- Left: the road with an entry lane (bottom) and an exit lane (top). The gate is on the entry lane.
- Middle: Lot A (top row) and Lot B (bottom row) face the aisle. Behind each row is a 15 mm **head wall** that holds the bay sensors and lights.
- Right: the controller area (ESP32 and power supply) and the title block.

## Building the board

1. Base: 5 mm foam board or 3–5 mm MDF, A2. Glue the printed template on (spray glue).
2. Head walls: strips of foam board 15 mm wide and about 20 mm high along the two head-wall areas.
3. Drill the marked holes (crosshairs) and run all wires **under** the board to the controller area.
4. Raise the board on 2–3 cm feet (bottle caps or wood strips) so wires fit underneath.
5. Gate: servo next to the entry lane at the "SERVO" mark, arm from a coffee stirrer or a 3D-printed arm (about 55 mm). ESP32-CAM on a 6–8 cm post at the "CAM" mark, facing the stop line.
6. Plates: real 1:64 plates are too small to read. Print a plate card about **30 x 10 mm** (bold font, a plate that exists in the database, e.g. `TST-1274`) and stick it on the front of each car.

## Parts

| Part | Qty | Job |
|---|---|---|
| ESP32 DevKit (38-pin) | 1 | Controller: sensors, servo, lights, display, Wi-Fi to the gate service |
| ESP32-CAM (AI-Thinker), already working | 1 | Plate photo (`/capture`) |
| IR obstacle sensor FC-51 | 10 | 8 bays + entry beam + exit beam |
| WS2812B pixels (single PCB pixels or a strip cut up) | 9 | 8 bay lights + 1 gate light |
| SG90 (or MG90S) micro servo | 1 | Barrier arm |
| 0.96 in. I2C OLED (SSD1306) | 1 | Spaces display ("A: 2 free  B: 3 free") |
| 5 V 3 A power supply (barrel jack + adapter) | 1 | Powers everything |
| 1000 uF capacitor, 330 ohm resistor | 1 each | Light strip protection |
| Wires, terminal strip or breadboard, header pins | - | Wiring |
| 1:64 cars | 4–6 | Demo |

Optional: 74AHCT125 level shifter for the light data line (only if the lights flicker).

## Pin plan (ESP32 DevKit)

| What | GPIO | Notes |
|---|---|---|
| Bay A1, A2, A3, A4 | 34, 35, 36, 39 | Input-only pins: fine for the FC-51 (it has its own pull-up) |
| Bay B1, B2, B3, B4 | 32, 33, 25, 26 | |
| Entry beam | 27 | Car waiting at the gate |
| Exit beam | 14 | Car leaving |
| Servo signal | 13 | |
| Light data (WS2812B) | 16 | Through the 330 ohm resistor |
| OLED SDA / SCL | 21 / 22 | I2C |
| Free | 4, 5, 17, 18, 19, 23 | Spare |

Avoid GPIO 0, 2, 12 and 15 (they affect boot) and 6–11 (flash).

**Light order** on the data line (also printed on the template): pixel 0–3 = A1–A4, pixel 4–7 = B1–B4, pixel 8 = gate light.

## Power

- 5 V 3 A supply to a terminal strip: **5 V** to the servo, the lights, the ESP32 (VIN) and the ESP32-CAM (5V); **3.3 V** from the ESP32's 3V3 pin to the 10 IR sensors (so their outputs are 3.3 V, safe for the ESP32).
- All grounds joined (supply, ESP32, ESP32-CAM, servo, lights, sensors).
- 1000 uF capacitor across 5 V and GND at the light strip; the servo pulls current spikes when it moves.
- Budget: lights up to 0.55 A, servo up to 0.7 A, ESP32-CAM up to 0.3 A, ESP32 0.25 A: well under 3 A.

## How it behaves

- **Bay lights:** green = free, red = taken (from the bay's IR sensor, steady for 1 s before it counts).
- **Display:** free spaces per lot, updated from the bay sensors, so it still works without Wi-Fi.
- **Gate:**
  1. A car breaks the entry beam. The gate light turns amber.
  2. The ESP32 asks the gate service to check the car. The service takes a photo from the ESP32-CAM, reads the plate and decides (the same rules as now).
  3. **allow:** gate light green, barrier up until the car has passed (entry beam clear + 2 s). **deny:** red, barrier stays down. **review / inspect:** amber blinking, barrier stays down until security decides in the web app.
- **Exit:** the exit beam only logs the exit; the bay sensors already keep the counts right.

## Software still to build (next steps)

1. **Firmware** `hardware/lot_controller/lot_controller.ino`: read bays, lights, servo, OLED, Wi-Fi, calls below. Wi-Fi details in an ignored `wifi_secrets.h`, like the camera.
2. **Gate service routes for the device**, protected by a device key (kept in `python/.env` and `wifi_secrets.h`, never in the repo):
   - `POST /device/lots`: bay states and counts → updates `parking_lots.occupied_count`, adds `sensor_events` rows.
   - `POST /device/gate/entry`: fetches the photo from the ESP32-CAM, runs the existing check and returns the decision.
   - `GET /device/gate/{gate_event_id}`: lets the controller see when security decides a review.
3. **Database decision (needs approval):** Lots A and B are set to 50 spaces each. For the model either set them to 4 each during demos, or add two model lots. No change is made until you choose.
4. Tests for the new routes, then update the README and the Task 7 hardware section.
