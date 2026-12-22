# Hardware test records (physical model)

Test records for the physical model, in the course guide's format (ID, use case, steps, expected result, actual result, pass or fail). They extend the software test records in `submissions/task8/release_v1.0.0.pdf`.

Results are what was seen on the model and in the gate service log. Nothing is estimated. A test marked **Not yet run** has not been tried on the model.

Set-up: ESP32-S3-N16R8 lot controller (COM6, USB CDC On Boot enabled), AI-Thinker ESP32-CAM with a GC2145 sensor, 10 IR sensors on an LD1117V33 regulator fed by the 5 V 3 A adapter, 9 lights on the ESP32's 3V3 pin, SG90 servo, 16×2 LCD at 0x27 through the HW-024 level shifter. Pins and power: `hardware/model/README.md`.

## Part tests (breadboard, sketches in this folder)

| ID | Use case | Steps | Expected result | Actual result | Result |
|---|---|---|---|---|---|
| HW-01 | — | Upload `t1_blink`, open the Serial Monitor | Chip info, 16 MB flash, about 8000 KB PSRAM, "tick" | 16 MB flash, PSRAM 8192 KB, ticks printed (14 Dec). On COM6 it only printed after setting USB CDC On Boot to Enabled | Pass |
| HW-02 | UC-07 | `t2_ir_sensors`: one sensor on the regulator, hand in front, then away | TAKEN, then free | `A1(4)=TAKEN`, then free (17 Dec) | Pass |
| HW-03 | UC-07 | `t2b_ir_and_pixels`: block each bay sensor, then the entry and exit sensors | Bay light turns red when taken, green when free; gate light amber on entry; exit prints in Serial | All bay lights changed with their sensors and stayed on; `EXIT (GPIO 1) car` printed (17 Dec) | Pass |
| HW-04 | UC-07 | `t3_pixels` and `t3b_pixel_map`: light each pixel in turn | Correct colours; find each pixel's bay | On the 5 V rail all lights showed white (3.3 V data too weak; the level shifter did not help). On the ESP32's 3V3 pin the colours were right with `NEO_RGB`. Order found: A1–A4, gate, B4–B1; the code was changed to match | Pass (after fix) |
| HW-05 | UC-04 | `t4_servo`: type angles | The arm moves; find "down" and "up" | Moves; down = 90°, up = 0° (17 Dec) | Pass |
| HW-06 | UC-02 | `t5_lcd`: I2C scan, then text | Address found and text shown | Found 0x27; text and timer shown (17 Dec). An earlier scan showed junk addresses because the adapter was unplugged | Pass |
| HW-07 | UC-04, UC-07 | `t6_all_together`: all parts on the adapter, cars in bays, car at the entry | No reset, lights follow the bays, barrier opens | "Started because: power on", no brownout; A1–A4 and B2–B4 shown taken with real cars in them; barrier went up (17 Dec) | Pass |

## System tests (lot controller firmware + gate service + database)

Firmware: `hardware/lot_controller/lot_controller.ino`. Service routes: `python/app/device.py`. Lots set to 4 bays each in the database for the model (17 Dec, before: 50 each with 23 and 41 taken).

| ID | Use case | Steps | Expected result | Actual result | Result |
|---|---|---|---|---|---|
| HW-08 | UC-07 | Start the controller, put a car in bay B3 | Count sent; Lot B shows 1 of 4 in the web app | Serial: `Bay B3 taken`, `Counts sent: A 0, B 1`; service log `POST /device/lots 200` (17 Dec) | Pass |
| HW-09 | UC-04, UC-05 | Car with plate card TST-1274 (active permit) at the entry | APPROVED, barrier up, gate event `allow` | Gate event `allow TST-1274 0.981 Plate matches an active permit`; barrier opened (17 Dec) | Pass |
| HW-10 | UC-04, UC-06 | Car with TST-2644 (expired permit) at the entry | PLEASE WAIT, barrier stays down, open review | Gate event `inspect TST-2644 0.977 Permit has expired`; gate stayed on Security check (17 Dec) | Pass |
| HW-11 | UC-04, UC-06 | Card held badly (tilted or too far) | Unreadable plate goes to review, barrier stays down | Three gate events `review UNREADABLE 0.0 Plate read was unclear` (17 Dec) | Pass |
| HW-12 | UC-04 | Camera unplugged or off the network, car at the entry | NO CONNECTION, barrier stays down | Service log `POST /device/gate/entry 504` after 10 s; LCD showed NO CONNECTION (17 Dec) | Pass |
| HW-13 | UC-04, UC-11 | Capture and check from the web app's Gate tab | The model's gate acts as for a car: barrier up on allow | First try: check said ALLOW but the barrier stayed down, because the gate was still waiting on a deleted review (defect HW-D1). After the fix and a new upload, the user reported it working (17 Dec) | Pass (after fix) |
| HW-14 | UC-06 | Car on PLEASE WAIT; delete its review in the web app | Gate goes back to the free-space screen | 22 Dec: two cars waiting at the entry (17:11, card `TST-2644` as planned; the deleted records no longer show the plate). Each review was deleted, the controller stopped waiting within 11 s, and the student reported it correct | Pass |
| HW-15 | UC-07 | Laptop address changed (Ethernet unplugged) while the controller runs | Bay lights still change quickly | Before the fix: lights took several seconds, because each call to the old address hung (defect HW-D2). Fixed (1 s connect limit, 10 s back-off) and address updated; not timed again on the model | Not yet run (after fix) |
| HW-16 | UC-06 | Car on PLEASE WAIT after an unreadable photo; take a new photo in the Gate tab | New result applies to the car; the first unreadable check leaves the review list | 22 Dec: twice, a first read was wrong (`TST-JUUU`, `ST-2507`) and a Gate tab photo then gave the right result, which the gate applied. The first checks stayed in the review list, because only a plate saved as `UNREADABLE` was removed. Service changed the same day, then run again at 17:23: the first check was replaced by a clear `TST-5000` retake (allow, Lot A) and is gone from the records | Pass (after the change) |
| HW-17 | UC-07, UC-12 | Allowed car parks in a bay within 60 s | Its lot appears in the Activity tab's Lot column | 22 Dec: `TST-5000` parked 8 s after its allow and got Lot A; `TST-2507` got Lot B | Pass |
| HW-18 | UC-02 | Change a bay while the web app is open | Lot counts update by themselves within about 5 s | The live site serves the auto-refresh build (checked 17 Dec); not timed on a phone | Not yet run |
| HW-19 | UC-04 | Student plate card (TST-1411) at the entry, 07:00–22:00, Lot B with space | APPROVED, LCD "Go to Lot B", barrier up | 22 Dec: card `TST-2507` with a temporary student permit (`TST-1411` not printed): allowed, "park in Lot B", barrier up. The first read at the beam missed one character, so the allow came from a Gate tab retake | Pass |
| HW-20 | UC-04 | Student card outside 07:00–22:00, or with Lot B full | DENIED, barrier down, reason names the hours or the full lot | 22 Dec 17:15, Lot B 4 of 4 taken, card `TST-2507` (temporary student permit): service answered deny, "Every lot open to Student permits is full". The first read at the beam was unclear (`4OJU`), so the deny came from a Gate tab retake. LCD and barrier not yet confirmed; the hours case was not run | Partly: decision correct, LCD and barrier to confirm |
| HW-21 | UC-06 | Manual open from the Reviews screen (security account) | Barrier up; Activity shows "Manual open by <name>: <reason>" | 22 Dec 17:15: opened by hand from the admin account; Activity shows "Manual open by Test Admin: workers". Barrier not yet confirmed; not run from a security account | Partly: event saved, barrier and security account to confirm |
| HW-22 | NFR | Time a car at the entry after the 18 Dec speed change | Service answers in under 3 s (log line) | Before the change: median 4.2 s over 77 logged checks (17 Dec, 2.8 to 11.3 s) | Not yet run |

## Automated tests

`python/tests/test_device.py` covers the device routes with a fake database and camera: device key (401, 503 when off), lot counts and sensor events, unknown lot (400), gate entry decisions, review status (`pending`, `allow`, `gone`), the Gate tab signal, saving the parked lot (only for allowed cars) and removing a replaced unreadable check. Full suite: **91 passed** (17 Dec).

## Defects found on the model

| ID | Found in | Problem | Fix | Status |
|---|---|---|---|---|
| HW-D1 | HW-13, HW-14 | A deleted review left the gate on PLEASE WAIT for ever, and it ignored new checks | Service answers `gone` for a deleted check; firmware goes back to idle | Fixed (fa02e98) |
| HW-D2 | HW-15 | An unreachable service slowed the bay lights by several seconds | 1 s connect limit, 10 s back-off; firmware address updated | Fixed (46ebf6b) |
| HW-D3 | HW-04 | Lights all white on the 5 V rail | Lights powered from the ESP32's 3V3 pin | Fixed (wiring) |
| HW-D4 | HW-12 | The ESP32-CAM dropped off the network twice (once after the laptop changed network) | Press RST; power it from the 5 V rail with a short cable | Open |
| HW-D5 | HW-16 | A card cut off in the photo was refused: `TST-2644` read as `2644` and `TST-26` (22 Dec 17:20), because a piece of a plate matches no permit | Such a read now goes to security (review). The camera also needs to be aimed so the whole card is in the picture | Rule fixed, automated tests pass; camera aim open |
| HW-D6 | HW-17 | Bay lights changed late (reported 22 Dec): the board did not read the bays while it waited for the gate service (counts 0.6 to 4 s, saving the parked lot about 1.7 s, gate check 3 to 9 s) | Bay sensors and lights run in their own task on the controller | Fixed in the firmware; to be uploaded and run on the model |
