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
- **Two layers of cardboard**, each about 40 x 33 cm. The top layer is the parking: the printed pieces are glued on it at the "glue at" positions (mm from its top-left corner), with the aisle drawn between the lots. The bottom layer, 3–4 cm below on spacers, holds the ESP32-S3 on its breadboards, the DC socket, capacitor, 3.3 V regulator and level shifter. These are not printed: place them under the main hole.
- Left: the gate piece with the entry lane (bottom) and exit lane (top). Middle and right: Lot A (top row) and Lot B (bottom row) facing the aisle.

## Building the board

**Laser-cut version (14 Dec 2026):** `laser/` has cutting files for a laser-cut shop, in double-wall corrugated cardboard about 6.5 mm: top plate and bottom plate (400 x 330 mm each) and a parts sheet (walls, 3 slot-together posts, camera post, LCD stand, barrier arm), as DXF, plus `laser_cut_drawing.pdf` for the shop. (The generator script is in git history, commit be4c488, if the thickness changes.) The top plate has the layout engraved, 12 mm push-fit holes for the 9 bullet lights and 6 mm wire holes, so the paper template is not needed with this version.

Paper version:

1. Print `template_2xA4.pdf` at 100% and check the scale bar. Cut the pieces out along the dashed lines.
2. Top layer: glue each piece onto the cardboard at its "glue at" position (sheet 2 shows the layout). Draw the aisle between the lots.
3. Head walls: strips of cardboard 12 mm wide and about 20 mm high along the two head-wall areas.
4. Make the marked holes (crosshairs, about 6 mm; 12 mm for the main hole on the gate piece).
5. Bottom layer: same size, 3–4 cm below on spacers (bottle caps, cardboard tubes). Put the breadboards (ESP32-S3) and power parts under the main hole.
6. Wiring: cut each run in `wiring.md` to length, label both ends with its number, push it down its hole and run it under the top layer to the main hole (tape it every 10 cm). Plug it into the breadboard: signal wires to their ESP32 pin, 5 V / 3.3 V / GND to the rails. The lights are chained pixel to pixel in the order printed on them.
7. Gate: servo at the "SERVO" mark, arm from a coffee stirrer (about 40 mm, across the entry lane). ESP32-CAM on a 6–8 cm post at the "CAM" mark, facing the stop line (about 8 cm from the car's plate).
8. Plates: real 1:64 plates are too small to read. Print `plate_test_sheet.pdf`, find the smallest letter size the camera reads reliably (start with 5–6 mm letters, cards about 32–39 mm wide), and stick a card on the front of each car.

## Parts

| Part | Qty | Job |
|---|---|---|
| ESP32-S3-N16R8 DevKit (44-pin) | 1 | Controller: sensors, servo, lights, display, Wi-Fi to the gate service |
| 2 breadboards (830 holes) side by side | 2 | Hold the ESP32-S3 (it is wide). The 38-pin screw-terminal boards don't fit the S3 |
| ESP32-CAM (AI-Thinker), already working | 1 | Plate photo (`/capture`) |
| IR obstacle sensor FC-51 | 10 | 8 bays + entry beam + exit beam |
| WS2812B pixels (single PCB pixels or a strip cut up) | 9 | 8 bay lights + 1 gate light |
| SG90 (or MG90S) micro servo | 1 | Barrier arm |
| 16x2 LCD with I2C backpack (PCF8574, address 0x27 or 0x3F) | 1 | Gate display: total free spaces, or APPROVED / DENIED for the car at the gate; runs on 5 V |
| 5V-3.3V level shifter, 4 channels (HW-024) | 1 | Between the LCD's 5 V SDA/SCL and the ESP32-S3 (its pins are 3.3 V only); spare channels for the light data line |
| 5 V 3 A power supply + 5.5 x 2.5 mm DC socket | 1 | Powers everything (solder two wires to the socket) |
| LD1117 3.3 V regulator + two 10 uF capacitors | 1 | Separate 3.3 V for the 10 sensors, so the ESP32's own regulator is not overloaded |
| Power rails: the breadboard rails | - | Shared 5 V, 3.3 V and GND |
| 1000 uF capacitor, 330 ohm resistor | 1 each | Light strip protection |
| Solid-core hook-up wire (0.5 mm or 22 AWG) | ~22 m total | All runs (see `wiring.md`; black needs about 7.4 m) |
| Female Dupont jumper wires (20 cm) | 1 pack of 40 | Plug onto the sensor, servo and display pins; join to the long runs |
| Heat-shrink tube, wire labels or masking tape, hot glue | - | Joints, labels, holding wires under the board |
| Soldering iron and solder | - | Joining wires and the pixels |
| 1:64 cars | 4–6 | Demo |

If the lights flicker, send the light data through a spare channel of the level shifter.

## Pin plan (ESP32-S3-N16R8 DevKit)

| What | GPIO | Notes |
|---|---|---|
| Bay A1, A2, A3, A4 | 4, 5, 6, 7 | FC-51 has its own pull-up |
| Bay B1, B2, B3, B4 | 15, 16, 17, 18 | |
| Entry beam | 2 | Car waiting at the gate |
| Exit beam | 1 | Car leaving |
| Servo signal | 12 | |
| Light data (pixels) | 13 | Through the 330 ohm resistor |
| LCD SDA / SCL | 8 / 9 | I2C, through the level shifter (LCD side 5 V, ESP32 side 3.3 V) |
| Free | 10, 11, 14, 21, 39, 40, 41, 42, 47 | Spare |

Do not use: 0, 3, 45, 46 (they affect boot), 19 and 20 (USB), 43 and 44 (serial), 26–32 (flash), 33–37 (the N16R8's PSRAM), 38 and 48 (the board's RGB light). GPIO 22–25 don't exist on the S3.

**Light order** on the data line (also printed on the template), following the wire route: pixel 0–3 = A1, A2, A3, A4; pixel 4 = gate light; pixel 5–8 = B4, B3, B2, B1 (as built, 16 Dec).

## Power

- 5 V 3 A supply into the power rails. **5 V** goes to the servo, the lights, the LCD, the ESP32 (5V pin), the ESP32-CAM (5V), the level shifter's HV side and the 3.3 V regulator. **3.3 V** from the regulator goes to the 10 IR sensors (their outputs are then 3.3 V, safe for the ESP32) and the level shifter's LV side.
- All grounds joined (supply, ESP32, ESP32-CAM, servo, lights, sensors).
- 1000 uF capacitor across 5 V and GND at the light strip; the servo pulls current spikes when it moves.
- Budget: lights up to 0.55 A, servo up to 0.7 A, ESP32-CAM up to 0.3 A, ESP32 0.25 A: well under 3 A.

## How it behaves

- **Bay lights:** green = free, red = taken (from the bay's IR sensor, steady for 1 s before it counts).
- **Display (LCD at the gate):** no plate is shown. With no car at the gate it shows the total free spaces (both lots), updated from the bay sensors, so it still works without Wi-Fi. When a car is checked it shows **APPROVED** or **DENIED**, then goes back to the count once the car has gone.
- **Gate:**
  1. A car breaks the entry beam. The gate light turns amber.
  2. The ESP32 asks the gate service to check the car. The service takes a photo from the ESP32-CAM, reads the plate and decides (the same rules as now).
  3. **allow:** gate light green, barrier up until the car has passed (entry beam clear + 2 s). **deny:** red, barrier stays down. **review / inspect:** amber blinking, barrier stays down until security decides in the web app.
- **Exit:** the exit beam only logs the exit; the bay sensors already keep the counts right.

## Software (17 Dec 2026)

1. **Firmware** `hardware/lot_controller/lot_controller.ino` (written): bays, lights, servo, LCD, Wi-Fi and the calls below. The barrier opens only on "allow"; review/inspect waits for security's decision in the web app. Private settings in `wifi_secrets.h` (copy `wifi_secrets.example.h`; ignored by git).
2. **Gate service routes for the device** (`python/app/device.py`, tests in `python/tests/test_device.py`), protected by `DEVICE_KEY` in the `X-Device-Key` header (kept in `python/.env` and `wifi_secrets.h`, never in the repo):
   - `POST /device/lots`: counts per lot → `parking_lots.occupied_count`, plus one `sensor_events` row per car in or out.
   - `POST /device/gate/entry`: photo from `CAMERA_URL` (the ESP32-CAM), the existing check, returns only the decision and the gate event ID (no plate).
   - `GET /device/gate/{gate_event_id}`: `pending`, then the officer's `allow` or `deny`.
3. **Running it:** set `DEVICE_KEY`, `CAMERA_URL` (and optionally `GATE_LOT_NAME`) in `python/.env`; start the service with `--host 0.0.0.0` so the ESP32 can reach it; put the laptop's IP in `SERVICE_URL`.
4. **Lot sizes:** the course tasks use 50 spaces per lot. For a demo on the model only, run `database/model_lot_capacity.sql` (4 each) and switch back afterwards (see that file). With 50 the counts still work; the model only fills 4 of them.
