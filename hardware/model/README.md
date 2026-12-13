# Model board: design and build plan

The physical model for the final demo: **8 bays (Lot A 4, Lot B 4)**, one gate with a camera and a servo barrier, a light on every bay, and a spaces display. 8 bays is within the 5–10 range; change `N` in `make_template.py` to get 5–10 (for example `N = 5` gives 10 bays).

## Files

| File | What it is |
|---|---|
| `template_2xA4.pdf` | **Print this.** The board as cut-out pieces on 2 A4 sheets: sheet 1 = Lot A, the gate (lanes, stop line, servo, beams, camera, gate light, main hole) and the display base; sheet 2 = Lot B and a layout plan showing where each piece goes on the cardboard. Print at 100% ("actual size", not "fit"). |
| `wiring.md` | Wire list: every run with its colours, length and ESP32 pin, plus how much wire is needed. |
| `make_template.py` | Draws the template and the wire list. Run `python make_template.py`, then print `template_2xA4.html` to PDF with Edge. |
| `a2_version/` | The earlier one-piece version (A2 sheet or 9 A4 tiles, bigger bays). Kept for reference. |

Check the 100 mm scale bar (sheet 1) with a ruler after printing.

## Scale and layout

- Cars: **1:64 die-cast** (Hot Wheels size, about 75 x 32 mm). Cheap and easy to find.
- Bay 55 x 88 mm, lanes 36 mm, aisle 110 mm. Behind each row of bays is a 12 mm **head wall** strip that holds the bay sensors and lights.
- **Two layers of cardboard**, each about 40 x 33 cm. The top layer is the parking: the printed pieces are glued on it at the "glue at" positions (mm from its top-left corner), with the aisle drawn between the lots. The bottom layer, 3–4 cm below on spacers, holds the ESP32, power strip, DC jack, capacitor and 3.3 V regulator. These are not printed: place them under the main hole.
- Left: the gate piece with the entry lane (bottom) and exit lane (top). Middle and right: Lot A (top row) and Lot B (bottom row) facing the aisle.

## Building the board

1. Print `template_2xA4.pdf` at 100% and check the scale bar. Cut the pieces out along the dashed lines.
2. Top layer: glue each piece onto the cardboard at its "glue at" position (sheet 2 shows the layout). Draw the aisle between the lots.
3. Head walls: strips of cardboard 12 mm wide and about 20 mm high along the two head-wall areas.
4. Make the marked holes (crosshairs, about 6 mm; 12 mm for the main hole on the gate piece).
5. Bottom layer: same size, 3–4 cm below on spacers (bottle caps, cardboard tubes). Put the ESP32 terminal board and power parts under the main hole.
6. Wiring: cut each run in `wiring.md` to length, label both ends with its number, push it down its hole and run it under the top layer to the main hole (tape it every 10 cm). Screw it into the ESP32 terminal board or the power strip. The lights are chained pixel to pixel in the order printed on them.
7. Gate: servo at the "SERVO" mark, arm from a coffee stirrer (about 40 mm, across the entry lane). ESP32-CAM on a 6–8 cm post at the "CAM" mark, facing the stop line (about 8 cm from the car's plate).
8. Plates: real 1:64 plates are too small to read. Print `plate_test_sheet.pdf`, find the smallest letter size the camera reads reliably (start with 5–6 mm letters, cards about 32–39 mm wide), and stick a card on the front of each car.

## Parts

| Part | Qty | Job |
|---|---|---|
| ESP32 DevKit (38-pin) | 1 | Controller: sensors, servo, lights, display, Wi-Fi to the gate service |
| ESP32 38-pin screw-terminal expansion board | 1 | Holds the ESP32; wires screw in, nothing to solder on the ESP32 |
| ESP32-CAM (AI-Thinker), already working | 1 | Plate photo (`/capture`) |
| IR obstacle sensor FC-51 | 10 | 8 bays + entry beam + exit beam |
| WS2812B pixels (single PCB pixels or a strip cut up) | 9 | 8 bay lights + 1 gate light |
| SG90 (or MG90S) micro servo | 1 | Barrier arm |
| 0.96 in. I2C OLED (SSD1306) | 1 | Spaces display ("A: 2 free  B: 3 free") |
| 5 V 3 A power supply + female DC jack with screw terminals | 1 | Powers everything |
| AMS1117 3.3 V regulator module | 1 | Separate 3.3 V for the 10 sensors and the display, so the ESP32's own regulator is not overloaded |
| Power strip: terminal block or Wago-style lever connectors | 1 set | Shared 5 V, 3.3 V and GND rails |
| 1000 uF capacitor, 330 ohm resistor | 1 each | Light strip protection |
| 22 AWG solid-core hook-up wire, 6 colours | ~35 m total | All runs (see `wiring.md`; black needs about 11 m) |
| Female Dupont jumper wires (20 cm) | 1 pack of 40 | Plug onto the sensor, servo and display pins; join to the long runs |
| Heat-shrink tube, wire labels or masking tape, hot glue | - | Joints, labels, holding wires under the board |
| Soldering iron and solder | - | Joining wires and the pixels |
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

**Light order** on the data line (also printed on the template), following the wire route: pixel 0–3 = A4, A3, A2, A1; pixel 4 = gate light; pixel 5–8 = B1–B4.

## Power

- 5 V 3 A supply into the power strip. **5 V** goes to the servo, the lights, the ESP32 (VIN), the ESP32-CAM (5V) and the 3.3 V regulator. **3.3 V** from the regulator goes to the 10 IR sensors and the display (their outputs are then 3.3 V, safe for the ESP32).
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
3. **Lot sizes:** the course tasks use 50 spaces per lot. For a demo on the model only, run `database/model_lot_capacity.sql` (4 each) and switch back afterwards (see that file).
4. Tests for the new routes, then update the README and the Task 7 hardware section.
