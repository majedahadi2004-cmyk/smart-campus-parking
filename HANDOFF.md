# Handoff: Smart Campus Parking

Written 16 November 2026, for the next assistant (or person) picking up this project.

**`README.md` is still the main project note.** This file is a short brief on where things stand today, what was done but not written up yet, and what to do next. Read the README in full before changing anything; more than one assistant works on this project. When you finish, add your changes to the README's Change log and either update this file or fold it into the README.

## In one paragraph

CSCI490 senior project (Majed Abdelhadi). One model gate and two lots, Lot A and Lot B, 50 spaces each. The React + Vite web app (`app/`) has all 8 storyboard screens plus Visitor passes, Permits and Staff, working against Supabase. The Python FastAPI gate service (`python/`) is through Phase 3 of `PYTHON_PROMPT.md`: it reads plates from photos (OpenCV + YOLO ONNX + EasyOCR), applies the permit rules, saves gate events and answers the Gate tab. A custom ESP32-CAM sketch exists. Sensors, the barrier and the forecast are not built.

## How to run it

| What | Command | Where |
|---|---|---|
| Web app | `npm install` (first time), then `npm start` → http://localhost:3000 | vault root, project folder or `app/` |
| Gate service | `.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000` | `python/` |
| Python tests | `.venv\Scripts\python -m pytest` (39 passed last run) | `python/` |
| Production build | `npm run build` | `app/` |

- Settings: `app/.env.local` (publishable key) and `python/.env` (secret key). Both are git-ignored. Never print, commit or move the secret key into browser code.
- Python venv is 3.12 (made with `uv`); the system Python 3.15 is too new for the vision libraries.
- Without a camera: `MOCK_CAMERA=true` in `python/.env`, Snapshot URL `http://localhost:8000/mock-camera/capture`, Permission check URL `http://localhost:8000/check-permission`.

## Database state (checked live in Supabase on 16 Nov 2026)

- Project `jcxqdzpdlafkruwoowka`. Schema matches the ERD, plus the `inspect` decision.
- Applied SQL files: `match_erd.sql`, `add_inspect_decision.sql`, `seed_sample_data.sql`, `review_plate_correction.sql`, `driver_lot_availability.sql`, `visitor_pass_security_role.sql`, `record_gate_check.sql`, **`review_photos_and_delete.sql`** (see below).
- `gate_events`: 217 rows (200 sample + 17 real test events from the Python service). 3 have a stored photo. 0 open reviews.
- `profiles`: only one account, an active admin. No security or staff account exists yet.
- Not applied / not written yet: `record_sensor_event.sql` (Phase 4). `sensor_events` still has no de-duplication key.
- Do not run `seed_sample_data.sql` again without asking: it replaces sample data and deletes every sensor event in both lots. The 17 real test events have no `[sample]` suffix, so the seed script won't remove them.

## Done but not in the README yet

The README's change log stops before these. Please write them up there.

1. **Review photos and deleting gate checks** (`database/review_photos_and_delete.sql`, applied):
   - `gate_events.photo_path` column and a private Storage bucket `gate-photos` (JPEG, 2 MB max). Admin and security can view; only admin can delete.
   - The gate service (`python/app/db.py`) uploads the photo **only for `review` and `inspect` checks**. Allow and deny photos are still discarded.
   - `delete_gate_events(ids)` function (admin only) deletes checks and their reviews. The app deletes the photos first through the Storage API (`app/src/lib/gateChecks.js`: `photoLinks`, `deleteGateChecks`).
   - **The README is now wrong in three places**: "Photos are not stored", "The web app does not store images", and "Photos for the review screen" under Planned. Update them.
2. **Custom camera sketch** `hardware/gate_camera/gate_camera.ino`: a smaller replacement for CameraWebServer that serves only `GET /capture` (one JPEG) and `GET /` (status). It has no live stream, because the stream froze the example on this sensor. So the Gate tab's MJPEG stream URL should be left empty with this sketch. `hardware/ESP32_CAM_SETUP.md` still describes the stock example and `:81/stream`; update it to match.
3. `hardware/test_plates.pdf`: printable test plates for the model gate.

## Watch out for

- **The Wi-Fi name and password are written in plain text in `gate_camera.ino`.** Move them to a git-ignored `secrets.h` (with a `secrets.example.h`) before this folder is committed or shared, and change the password if it has already been shared.
- **Photo retention (done 1 Dec 2026):** `python/app/retention.py` deletes a review photo once its review is decided, and after 30 days at most. It runs when the gate service starts and every 60 minutes, and only while the service is running. Tests: `tests/test_retention.py`.
- The plate reader has only been tested on synthetic images (31/31 readable photos correct, heavy blur → review). It has not been tested on real camera photos, at night or at an angle.
- The YOLO detector (`python/models/plate_detector.onnx`, AGPL-3.0) is not in Git; the download link and hash are in `requirements-vision.txt`.
- The submitted `Smart Campus Parking Deliverables.docx` still describes 5 spaces per lot and no `inspect` decision. Do not edit it unless the user asks.
- Leaked password protection is still off in Supabase (security advisor warning).

## Next steps, in order

1. Update `README.md` with the three items under "Done but not in the README yet", and fix `ESP32_CAM_SETUP.md`.
2. Move the camera Wi-Fi credentials out of the sketch.
3. Test with the real ESP32-CAM: Capture and check from the Gate tab, using the printed test plates; record read accuracy and timing.
4. ~~Add a photo retention rule.~~ Done.
5. Create a security account (Supabase invite → Staff tab) and test that only Overview, Reviews and Visitor passes show.
6. Phase 4 of `PYTHON_PROMPT.md`: `record_sensor_event.sql` (stop for the user to run it), `POST /sensor-events` with a device key, a test script.
7. Course documents still owed: DFD, requirement traceability matrix, test records, technical report (see "Course requirements" in the README). Week 13 is testing and demo rehearsal; Week 14 is the live demo.
8. Later: barrier design (ask the user to choose), MQTT, the forecast (only once there is real sensor data), a proper staff invite flow (Edge Function or the FastAPI service), and turning on leaked password protection.

## Working rules (short version)

- Database changes go in a new, re-runnable `.sql` file in `database/`; the user runs it in the SQL Editor, unless they ask you to apply it.
- No UI library or router package in the app; styling stays in `app/src/styles.css`.
- Use npm. Keep Python code and notes in `python/`, separate from the app.
- After every change: test it, then add a dated line to the README's Change log.
