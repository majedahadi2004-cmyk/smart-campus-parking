# Smart Campus Parking

CSCI490 (Information Systems Development) senior project by Majed Abdelhadi (12234947).

This is the single project note. It replaces the old `HANDOFF.md`, `database/README.md` and `python/README.md`. Read it before changing anything, and update it after any change, because more than one assistant works on this project.

Last updated: 22 December 2026.

## Contents

1. [Project summary](#project-summary)
2. [Folder layout](#folder-layout)
3. [Run the web app](#run-the-web-app)
4. [Current status](#current-status)
5. [Database](#database)
6. [Camera and permission-check service](#camera-and-permission-check-service)
7. [Planned tools](#planned-tools)
8. [Course requirements](#course-requirements)
9. [Design deliverables](#design-deliverables)
10. [Next steps](#next-steps)

## Project summary

The prototype has one model gate and two parking lots, **Lot A** and **Lot B**, with 50 spaces each (100 in total).

- **Drivers** see how many spaces are free in each lot and which lot is recommended.
- **At the gate**, the ESP32-CAM captures the license plate. The system checks it against permits and visitor passes and records **allow**, **deny**, **review** (unclear plate) or **inspect** (officer checks the car). The barrier opens only after an allow.
- **Security officers** decide the review cases (unclear plate, only part of a plate read, or no clear match).
- **Administrators** manage staff accounts and permits, set up the gate camera, and watch gate activity.
- **Bay sensors** on the physical model keep each lot's count up to date.

A cardboard **physical model** (`hardware/`) runs the whole flow: 8 bays with IR sensors and lights, an entry gate with the ESP32-CAM, a servo barrier and an LCD. Its ESP32-S3 talks to the gate service over Wi-Fi (HTTP).

## Folder layout

The vault root is the `Senior Project` folder.

| Path | What it is |
|---|---|
| `CSCI490 Semester Project Guide_Session1.pdf` | Course guide: deliverables, grading and milestones |
| `Smart Campus Parking.pptx` | Project proposal slides |
| `Smart Campus Parking Tools Guide.docx` | Hardware, AI and software tools planned for the project |
| `Smart Campus Parking Deliverables.docx` | Storyboard, use cases and ERD (submitted deliverables) |
| `package.json` | Lets `npm start` run the app from the vault root |
| `Smart Campus Parking/README.md` | This note |
| `Smart Campus Parking/package.json` | Lets `npm start` run the app from the project folder |
| `Smart Campus Parking/app/` | React + Vite web app (all staff screens and the driver view) |
| `Smart Campus Parking/database/` | Supabase notes and SQL scripts |
| `Smart Campus Parking/python/` | Python gate service (FastAPI): permission check, plate reading, `/api` routes for staff actions, tests |
| `Smart Campus Parking/hardware/` | Physical model: lot controller firmware (`lot_controller/`), camera sketch (`gate_camera/`), part tests and test records (`tests/`), model plans and laser files (`model/`), ESP32-CAM guide. Wi-Fi settings files (`wifi_secrets.h`) are not committed |
| `Smart Campus Parking/submissions/` | Course deliverables, one folder per task (`task1` … `task8`, `sign`, `change_requests`): HTML sources and the PDFs handed in |
| `Smart Campus Parking/Task N/` | Local copies of what was submitted for each task (not committed) |

Keep each part in its own folder. Python code, its dependency file and its notes belong in `python/`, separate from the React app.

## Run the web app

Open the project in VS Code, then open a terminal (**Terminal → New Terminal**) and run:

```sh
npm install
npm start
```

- `npm start` works from the `Senior Project` folder, the `Smart Campus Parking` folder or the `app` folder. The two outer folders only have a small `package.json` that passes the command on to `app/`.
- `npm install` is only needed the first time, or after the dependencies change.
- The app opens in the browser at http://localhost:3000. Press **Ctrl + C** in the terminal to stop it.
- Other commands: `npm run build` makes a production build in `app/dist/`, and `npm run preview` serves that build.
- Node.js 20.19 or later is required (check with `node -v`).
- Use npm. The lock file is `app/package-lock.json`.
- Supabase settings are in `app/.env.local`. Keep that file private (Git ignores it). Copy `app/.env.example` for a new setup. After editing it, stop and restart the app.
- Never put a Supabase service role key or secret key in browser code.

**Python gate service** (in `python/`). First time: copy `.env.example` to `.env` and fill in the Supabase URL and secret key. Then, from the `python` folder:

```sh
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
.venv\Scripts\python -m pytest
```

The service runs at http://localhost:8000 (`/health`, `/check-plate`, `/check-permission`, `/device/...` for the model, `/docs` for a test page). For the physical model, start it with `--host 0.0.0.0` instead of `--reload` so the ESP32 can reach it over Wi-Fi. Plate reading needs the vision libraries once and the plate detector file in `python/models/plate_detector.onnx` (download link and hash in `python/requirements-vision.txt`); the first start downloads EasyOCR's models and takes longer. Without the detector file, the service still works but reads the whole photo, which is slower. In the Gate tab's Camera settings, set **Permission check service URL** to `http://localhost:8000/check-permission`. The camera setup is in `hardware/ESP32_CAM_SETUP.md`; without the camera, set `MOCK_CAMERA=true` in `python/.env` and use `http://localhost:8000/mock-camera/capture` as the Snapshot URL.

Source files are in `app/src/`:

| File | Purpose |
|---|---|
| `App.jsx` | Sign-in, set-new-password screen (from a reset link), profile check, top bar with tabs per role, shared lot counts |
| `screens/Overview.jsx` | Screen 2: summary cards, recommendation, lot cards |
| `screens/Gate.jsx` | Screens 4–5 (admin): camera, Capture and check, result cards, camera settings with test and Demo mode, lot model, photo check timeline |
| `screens/Activity.jsx` | Screen 8 (admin): gate events with decision and date filters |
| `screens/ReviewQueue.jsx` | Screen 6 (admin, security): open review and inspect cases |
| `screens/ReviewDecision.jsx` | Screen 7 (admin, security): plate correction, possible match, Allow / Deny |
| `screens/Driver.jsx` | Screen 3: driver view at `#/driver`, no sign-in |
| `screens/VisitorPasses.jsx` | UC-08 (all staff): list, new pass, extend |
| `screens/Permits.jsx` | UC-09 (admin): vehicles and permits |
| `screens/Staff.jsx` | UC-10 (admin): roles and access |
| `components/ui.jsx` | Shared pieces: decision tag, plate box, error banner, empty and loading states, page header, toast |
| `lib/format.js`, `lib/routes.js` | Date and text helpers; tab list per role and hash routing |
| `supabaseClient.js` | Supabase connection |
| `styles.css` | All styling (green `#176b4b` theme) |
| `main.jsx` | App entry point |

## Current status

**Working now** (all 8 storyboard screens plus UC-08, UC-09 and UC-10)

- Supabase staff sign-in and sign-out; **Forgot password?** on the sign-in page (22 Dec) emails a reset link that opens "Set a new password". The real email is not tested yet (UAT-07); the site address must be in Supabase → Authentication → URL Configuration.
- Staff profile check: only users with an active profile can use the app.
- Top bar with tabs for each role. Admin: all tabs. Security: Overview, Reviews, Visitor passes, Violations. Staff: Overview, Visitor passes. Opening a tab your role can't use goes back to Overview.
- **Overview** (Screen 2): lot cards, free spaces, recommendation with ties and "No free spaces", and the 12-hour forecast.
- **Driver view** (Screen 3, `#/driver`, no sign-in): recommended lot and free spaces, built for phones, and a 6-hour forecast of free spaces. Link on the sign-in page.
- **Forecast** (18 Dec): public `GET /forecast` on the gate service; ridge regression on 10 weeks of **synthetic** history built from a class timetable (the brief's fallback), corrected by the current count. Held-out error 1.72 spaces vs 2.05 for the same-hour-last-week baseline (`python/forecast/EVALUATION.md`).
- **Manual barrier open** (18 Dec, Gate and Reviews screens, admin and security): reason and optional plate; saved in Activity as an allow "Manual open by <name>: <reason>" and opens the model's barrier.
- **Violations** (18 Dec, admin and security): report a violation (plate, type, lot, note, photo); list of reports. Photos go to the private bucket and are deleted after 30 days. Table from `database/violations.sql` (applied 18 Dec).
- **Lot and hour rules** (18 Dec): `permit_type_lots`, listed read-only on Permits; see "Course requirements".
- **Gate** (Screens 4–5, admin): camera stream and snapshot, Capture and check, result card for allow / deny / review / inspect, "Camera not reachable" banner, Save tests the camera, lot model. **Demo mode** (off by default) shows a random result from the sample data and saves nothing.
- **Reviews** (Screens 6–7, admin and security): open review and inspect cases, oldest first; correct the plate, see a possible match, Allow or Deny with a note. Guarded so two officers cannot decide the same case.
- **Activity** (Screen 8, admin): gate decisions with decision and date filters, 50 at a time, refreshes every 6 seconds, shows review outcomes.
- **Visitor passes** (UC-08, all staff): active and all passes, new pass, extend when the plate already has one.
- **Permits** (UC-09, admin): search plates, add vehicles and permits, suspend, reactivate, cancel.
- **Staff** (UC-10, admin): change role, set active or inactive (not for your own account), add a profile for a login made in Supabase.

- **Live site:** https://smart-campus-parking-topaz.vercel.app (Vercel). The driver view opens by default; staff sign in at `#/signin`. A printable driver sign with a QR code to the site is in `submissions/sign/`.
- **Gate service** (`python/`): permission check from a photo, typed-plate check, and `/api` routes for every staff action (passes, vehicles and permits, reviews, staff), each with a server-side role check, input validation, one error format and a request log. Device routes for the physical model (`python/app/device.py`, see "Physical model" below). 125 tests pass (22 Dec).
- **Live updates:** the Reviews list refreshes every 4 seconds and the lot counts every 5 seconds, so cars sent to security and bay changes on the model appear without pressing Refresh.
- **Release v1.0.0** (Task 8, 13 Dec 2026): tested and tagged; test plan, results, traceability matrix, defect log, deployment and recovery plan in `submissions/task8/release_v1.0.0.pdf`; summary in `RELEASE_NOTES.md`. Live checks: `python/tools/api_demo.py`, `python/tools/e2e_check.py`; data backup (all 10 tables): `python/tools/backup_data.py`.
- **Final documents:** Week 14 draft report (`submissions/report/`), presentation, demo script and Q&A (`submissions/presentation/`), Week 15 final report with the operating guide and appendices (`submissions/final_report/final_report.pdf`, built by `make_final_report.py`), data flow diagrams (`submissions/dfd/`).
- **Test accounts:** `test.admin`, `test.staff` and `test.security` (passwords only in `python/.env`).

**Physical model** (working on the breadboard since 17 Dec 2026; not glued yet)

- **Lot controller** (`hardware/lot_controller/lot_controller.ino`, ESP32-S3): 8 bay sensors → bay lights (green free, red taken) and the LCD's free-space count; counts sent to the gate service on every change and every 30 s.
- **Entry gate:** a car in the entry beam turns the gate light amber; after 1.5 s (so the car stops) the service takes the ESP32-CAM photo, reads the plate and applies the rules. The LCD never shows the plate.
  - allow → APPROVED, barrier up, down after the car has passed;
  - deny → DENIED, barrier stays down;
  - review / inspect → PLEASE WAIT with a blinking light until security decides in the web app (or the review is deleted);
  - camera or network error → NO CONNECTION, barrier stays down.
- **Gate tab link:** a Capture and check in the web app drives the model's gate the same way. For a car on PLEASE WAIT it is a retake: the new result applies, and if the new photo is read clearly, a first check with an unclear read (decision `review`, still open) is removed from the review list. An `inspect` case always stays, and nothing is removed after a manual open or a second unclear photo.
- **Where the car parked:** the first bay taken within 60 s of an allow puts that lot on the gate event (Activity's Lot column). A best guess: two cars close together can be swapped.
- **Device routes** (key in the `X-Device-Key` header, `DEVICE_KEY` in `python/.env` and `wifi_secrets.h`): `POST /device/lots`, `POST /device/gate/entry`, `GET /device/gate/signal`, `GET /device/gate/{id}`, `POST /device/gate/{id}/parked`, `POST /device/gate/{id}/replaced`.
- **Test records:** `hardware/tests/TEST_RECORDS.md` (part tests HW-01 to HW-07, system tests HW-08 to HW-22, of which HW-14 to HW-22 are not run yet, defects).
- **Running it:** set `DEVICE_KEY` and `CAMERA_URL` in `python/.env`; copy `hardware/lot_controller/wifi_secrets.example.h` to `wifi_secrets.h` and fill in the Wi-Fi, the laptop's address (`SERVICE_URL`) and the same key. The laptop, controller and camera must be on the same 2.4 GHz network; if the laptop's address changes, update `SERVICE_URL` and upload again.

**Limits**

- The database stores only a count per lot, so in the web app's lot model which bays look occupied is only an example.
- The service keeps the Gate tab signal in memory, so the model follows Gate tab checks only when they go through the laptop's service (not the live site).

**Planned**

- A one-step "invite staff" form. Creating a login needs Supabase's secret key, so it must run in a Supabase Edge Function or the FastAPI service. Today the admin invites the user in Supabase, then adds the profile in the Staff tab.
- Real occupancy history for the forecast (it uses synthetic history today).
- Plate accuracy on 100+ real photos (tool ready: `python/accuracy/README.md`).

## Database

The database is hosted in Supabase. There is no local database file.

**Lot sizes now:** Lot A and Lot B are set to **4 spaces each** for the physical model (17 Dec 2026, with approval; before: 50 each, 23 and 41 taken). Set them back to 50 after the model demos.

- Project URL: https://jcxqdzpdlafkruwoowka.supabase.co
- Dashboard: https://supabase.com/dashboard/project/jcxqdzpdlafkruwoowka

**Tables:** `profiles`, `parking_lots`, `vehicles`, `vehicle_permits`, `visitor_passes`, `sensor_events`, `gate_events`, `security_reviews`. Login accounts are in Supabase's own `auth.users`.

The database matches the ERD. [`database/match_erd.sql`](database/match_erd.sql) was applied on 13 Nov 2026, so the ERD and data dictionary in the deliverables describe the real database. Columns (checked in Supabase on 13 Nov 2026):

| Table | Columns | Sample rows |
|---|---|---|
| `profiles` | `user_id`, `display_name`, `role` (`admin`, `staff` or `security`), `is_active` | 1 (the admin) |
| `parking_lots` | `id`, `name`, `capacity`, `occupied_count`, `is_active` | 2: Lot A 23 of 50 taken, Lot B 41 of 50 taken |
| `vehicles` | `id`, `plate_number`, `owner_id`, `created_at` | 12 |
| `vehicle_permits` | `id`, `vehicle_id`, `permit_type`, `status`, `valid_from`, `valid_until` (dates) | 12 (active, suspended, revoked, one expired) |
| `visitor_passes` | `id`, `plate_number`, `valid_from`, `valid_until`, `host_id` | 4 |
| `sensor_events` | `id`, `lot_id`, `event_type`, `created_at` | 60 over 8 hours |
| `gate_events` | `id`, `plate_number`, `lot_id`, `decision` (`allow`, `deny`, `review`, `inspect`), `confidence`, `decision_reason`, `occurred_at`, `vehicle_id`, `permit_id`, `visitor_pass_id` | 200 random over 7 days (last run: 127 allow, 18 deny, 27 review, 28 inspect) |
| `security_reviews` | `id`, `gate_event_id`, `reviewer_id`, `final_decision` (`allow`, `deny`), `notes`, `reviewed_at` | One per review or inspect event (last run: 55, 8 open) |

**Gate decisions:**

| Decision | Meaning | Sample reasons |
|---|---|---|
| `allow` | Barrier opens | Active permit, valid visitor pass |
| `deny` | Barrier stays closed | Unknown plate, revoked permit |
| `review` | Plate read was unclear. An officer checks the camera photo | Low confidence (0.35–0.69) |
| `inspect` | Plate matched, but an officer checks the car itself at the gate | Suspended or expired permit, random spot check |

`inspect` was added on 13 Nov 2026 by [`database/add_inspect_decision.sql`](database/add_inspect_decision.sql).

The full schema and the row-level security are in `database/schema.sql` and `database/security.sql`; `database/README.md` explains the order to run the files.

**Sample data:** [`database/seed_sample_data.sql`](database/seed_sample_data.sql) loads made-up data. Every plate starts with `TST-` and every sample gate event's reason ends with `[sample]`. The script deletes its old rows first, so it can be run again. Gate events are random, busier in campus daytime (UTC+2), so each run gives different times, plates and outcomes. Run `add_inspect_decision.sql` before it on a new database.

- Running it again deletes **every** sensor event in Lot A and Lot B. The model's bay sensors now write real sensor events, so don't run it without a backup.
- To remove the sample data, delete rows whose plate starts with `TST-` and gate events whose reason ends with `[sample]`.

**Access:** row-level security lets only active `admin`, `staff` or `security` profiles read data. Gate events, sensor events and reviews are limited to `admin` and `security`.

**Sensor events:** the gate service adds one `sensor_events` row per car in or out when the model's count changes, so a repeated report with the same count adds nothing.

[`database/demo_lot_capacity.sql`](database/demo_lot_capacity.sql) sets both lots to 50 spaces; [`database/model_lot_capacity.sql`](database/model_lot_capacity.sql) sets them to 4 for model demos.

Put reviewed migrations, seed data and schema notes in `database/`. Database credentials stay in `app/.env.local`.

## Camera and permission-check service

The admin page sends a captured ESP32-CAM photo to the permission-check endpoint.

The request is multipart form data:

- `image`: the photo.
- `lot_id`: optional.
- Header `Authorization: Bearer <Supabase user token>`.

The response is JSON:

- `decision`: `allow`, `deny`, `review` or `inspect` (required).
- `plate_number`, `decision_reason` and `gate_event_id`: optional.

Rules:

- The service must check the Supabase token and the admin role on the server. Hiding a button in the browser is not security.
- The camera and the service must allow requests from the web app's address (CORS).
- Review photos are kept in the private `gate-photos` bucket and deleted once the review is decided (30 days at most).

The service is built (`python/app/main.py`); see the Python commands under "Run the web app".

## Planned tools

From the Tools Guide. Changes since: the guide lists MySQL, but the project uses Supabase (PostgreSQL); it lists MQTT for sensor counts, but the model sends them to the gate service over HTTP (simpler, no extra broker); it lists HC-SR04 or IR sensors, and the model uses IR sensors.

| Area | Tools |
|---|---|
| Hardware | ESP32-CAM (plate photo), ESP32-S3 (sensors, barrier, display), IR sensors, SG90 servo barrier arm, 16×2 LCD spaces display, addressable lights |
| AI and images | OpenCV, YOLO (find the plate), EasyOCR (read the plate; low confidence goes to review), scikit-learn (hourly forecast) |
| Software | Arduino framework, Python + FastAPI, React, HTTPS, HTTP from the model to the gate service, Supabase |

Privacy rules from the proposal:

- Post a notice before a plate is captured.
- Delete plate images after a set time. Done (1 Dec 2026): the gate service deletes a review photo once the review is decided, and after 30 days at most (PHOTO_RETENTION_DAYS). The sweep runs at start-up and every hour (PHOTO_CLEANUP_MINUTES). The gate event, decision and note are kept.
- Limit logs to authorized roles.
- Use counts for forecasting and never track individual people.

## Course requirements

Summary of the CSCI490 Semester Project Guide.

| Deliverable | Weight | When |
|---|---|---|
| Project proposal (presentation) | 5% | Weeks 1–2 |
| Storyboard | 10% | Weeks 3–4 |
| Use cases | 10% | Weeks 4–6 |
| Ethics quiz | 5% | Week 6 |
| ERD and data dictionary | 10% | Weeks 7–8 |
| Implementation (weekly demos) | 40% | Weeks 9–13 |
| Final presentation and live demo | 10% | Week 14 |
| Technical report | 10% | End of term |

What each deliverable needs:

- **Storyboard:** every UI screen, numbered, with arrows for the flow. A strong one has a screen for every use case, empty/error/success states, and notes on each control.
- **Use cases:** one diagram plus one full table per use case. Each table has the ID and name, actors, preconditions, a numbered main flow, alternative flows that point to step numbers, and postconditions.
- **ERD:** every table and field, primary and foreign keys, cardinality on each relationship, and a data dictionary (table, field, type, key, description).
- **Implementation milestones:**
  - Week 9: repository, database from the ERD, sign-in.
  - Week 10: create/read/update/delete for the main tables, with validation.
  - Week 11: screens wired to the back end.
  - Week 12: all use cases, roles, reports and error handling.
  - Week 13: testing, installation and demo rehearsal.
- **Also required:** a DFD, a requirement traceability matrix (requirement → use case → screen → table → test), and a test record for each test case (ID, steps, expected result, actual result, pass/fail).
- **Technical report sections:** overview, requirements, system design, database design, implementation, testing, screenshots, conclusions, references.

**Progress against the guide (18 Dec 2026)**

| Deliverable | Status |
|---|---|
| Project proposal | Done (Task 1) |
| Storyboard | Done (Task 2, Deliverables docx) |
| Use cases | Done (Deliverables docx) |
| Ethics quiz | Asked the instructor by email; waiting for the answer |
| ERD and data dictionary | Done (Task 5) |
| Implementation | Done: web app, gate service, database, release v1.0.0 (Tasks 6–8) and the physical model |
| Traceability matrix and test records | Software: Task 8 PDF. Hardware: `hardware/tests/TEST_RECORDS.md` and `submissions/task8/release_v1.1_addendum.pdf` (updated matrix rows) |
| DFD | Done: `submissions/dfd/dfd.pdf` (context and level 1, 18 Dec) |
| Final presentation | In progress: `submissions/presentation/` (live demo, recorded backup and AI-use statement still to do) |
| Technical report | In progress: `submissions/report/` |

## Design deliverables

Note: the submitted deliverables were written for the earlier five-space design. The project now uses 50 spaces per lot.

The submitted file is `Smart Campus Parking Deliverables.docx`.

**Storyboard: 8 screens**

1. Sign in
2. Parking overview
3. Driver availability (phone)
4. Gate camera
5. Gate result (allow / deny / review)
6. Review queue
7. Review decision
8. Gate activity

The file also has a flow map and a page of empty, error and success states.

**Use cases: 12**

| ID | Use case | Actor |
|---|---|---|
| UC-01 | Sign in | Administrator, Security Officer |
| UC-02 | View lot availability (includes UC-03) | Driver |
| UC-03 | Get lot recommendation | Driver |
| UC-04 | Process gate entry (includes UC-05) | Driver |
| UC-05 | Capture plate image | ESP32-CAM |
| UC-06 | Review uncertain read (extends UC-04) | Security Officer |
| UC-07 | Update lot occupancy | Parking Sensors |
| UC-08 | Issue visitor pass | Security Officer |
| UC-09 | Manage parking permits | Administrator |
| UC-10 | Manage staff accounts | Administrator |
| UC-11 | Configure gate camera | Administrator |
| UC-12 | Monitor gate activity | Administrator |

**ERD:** 9 tables (the 8 project tables plus `auth.users`), 11 relationships and a full data dictionary.

Design choices to keep consistent in code:

- Drivers do not need accounts, so a vehicle's owner is optional.
- Visitor passes store the plate as text.
- A gate event links to the vehicle, permit or pass it matched. These links are empty when access is denied.
- Only `review` and `inspect` results get a security review, and at most one each. (The submitted deliverables only know `allow`, `deny` and `review`; `inspect` was added on 13 Nov 2026.)
- Permits follow the lot and hour rules in `permit_type_lots` (faculty: Lot A and B all day; staff: both lots 06:00–20:00; students: Lot B 07:00–22:00, campus time). The gate sends an allowed car to the open allowed lot with the most free spaces and refuses it outside its hours or when those lots are full. Visitor passes work in any lot. The rules are listed on the Permits screen (read only; change them in Supabase).

## Next steps

1. Write the individual reflection in Appendix F (`submissions/final_report/appendices.html`), then run `make_final_report.py` again.
2. Upload the new firmware (LCD shows the lot) and time 20 gate checks on the model (HW-22, NFR-01).
3. Test the password reset email on the live site and file one violation report with a photo.
4. Finish the model: run the open system tests (HW-14 to HW-21), glue it, power the ESP32-CAM from the 5 V rail, add wire slack for the hinged lid.
5. Take the 100+ plate accuracy photos and run `python/tools/plate_accuracy.py`.
6. Compare the lot count with a manual count over 50 movements (O4).
7. Final presentation: add the model photo to slide 4, rehearse the live demo, record the backup video.
8. Set the lots back to 50 spaces after the model demos.
9. Ethics quiz: follow up on the instructor's email answer.
10. CR-01 still has blank decision and signature boxes: ask the sponsor.
11. Decide on a final release tag (only `v1.0.0` exists).
12. Turn on leaked password protection in Supabase (Authentication → Policies), flagged by the security advisor.

## Change log

- 22 Dec 2026: Lot controller: the bay sensors and lights run in their own task, so a light no longer waits for the gate service (HW-D6). Upload the firmware again; not yet run on the model.
- 22 Dec 2026: Cut-off plates go to security: a read that is only a piece (3 or more characters) of a registered plate is `review`, not `deny` (`partial_matches` in `python/app/rules.py`). Found on the model: `TST-2644` was read as `2644` and `TST-26` and refused (HW-D5). A clear Gate tab retake now removes the car's unclear first check. The final report and slides still show the earlier rule and test count; update them at the next rebuild.
- 22 Dec 2026: Week 15 final report built (`submissions/final_report/final_report.pdf`: report, operating guide, appendices A–F) and checked against the rubric and the repository. FR-19 to FR-22, UC-13 and UC-14 added to the requirements. The reflection is left blank for the student.
- 22 Dec 2026: "Forgot password?" on the sign-in page. Checked in the browser with the email call intercepted; no real email sent yet.
- 22 Dec 2026: 9 new tests (125 pass): visitor pass before, inside and after its window; photos kept only for reviews; violation photo upload and deletion; admin adds staff and changes roles.
- 22 Dec 2026: `backup_data.py` now also covers `permit_type_lots` and `violations` (it skipped them before). Fresh-setup order in `database/README.md` corrected; `seed_sample_data.sql` creates Lot A and Lot B and casts the permit type. Not yet run on a new project.
- 22 Dec 2026: Gate time re-read from the service log: median 4.2 s over 77 checks on 17 Dec (NFR-01 still not met). Report, slides and Q&A use this instead of the single 4.6 s check.
- 3 Nov 2026: Combined the project notes into this README and cleaned the vault.
- 3 Nov 2026: `npm start` now works from the vault, project or app folder (port 3000).
- 3 Nov 2026: Changed to 50 spaces per lot. The admin lot model now draws one bay per space.
- 4 Nov 2026: Checked Supabase. All 8 tables exist, but their columns differed from the ERD.
- 4 Nov 2026: Added `database/match_erd.sql` to make the database match the ERD. Waiting to be run in the SQL Editor.
- 13 Nov 2026: Ran `database/match_erd.sql` in Supabase. The database now matches the ERD. The tables were empty apart from the two lots and one profile, so no real data was lost.
- 13 Nov 2026: Added `database/seed_sample_data.sql` and loaded the sample data (all plates `TST-`). Checked by row count.
- 13 Nov 2026: Rewrote the Database section with the real columns and sample data.
- 13 Nov 2026: Checked the app against the new schema. Signed in as admin: lot counts, the Lot A recommendation, both lot models and the 8 latest gate events match Supabase, with no console errors.
- 13 Nov 2026: Added a launch config in the vault root so the app can be started from a browser preview.
- 13 Nov 2026: Added the `inspect` gate decision (`database/add_inspect_decision.sql`, applied). The app shows it as a blue pill and accepts it from the permission service.
- 13 Nov 2026: `seed_sample_data.sql` now makes 200 random gate events over 7 days (allow, deny, review, inspect), and a security review for every review and inspect event. Re-ran it: 127 allow, 18 deny, 27 review, 28 inspect; 55 reviews, 8 open.
- 13 Nov 2026: Started building the storyboard screens from `BUILD_PROMPT.md`. The app now has a top bar with tabs per role (hash routes such as `#/gate`). Code is split into `app/src/screens/`, `app/src/components/ui.jsx` and `app/src/lib/`. `AdminGatePanel.jsx` was replaced by `screens/Gate.jsx`.
- 13 Nov 2026: Gate tab (Screens 4–5): result cards for allow, deny, review and inspect; "Camera not reachable" banner; Save tests the camera; Demo mode builds a result from sample data and saves nothing. Checked all four cards and the camera error in the browser.
- 13 Nov 2026: Activity tab (Screen 8): decision and date filters, 50 rows at a time, 6-second refresh, review outcomes ("→ denied by …"). Counts for every filter matched the database.
- 13 Nov 2026: Reviews tab (Screens 6–7): queue of open review and inspect cases, oldest first; decision page with possible match, note, Allow and Deny. Decided one sample case (TST-7143, deny) to test it.
- 13 Nov 2026: Permits tab (UC-09) and Staff tab (UC-10). Added test vehicle `TST-0001` with a cancelled staff permit while testing (removed by the seed script).
- 13 Nov 2026: Added and applied `database/review_plate_correction.sql` (function `decide_review`), `database/driver_lot_availability.sql` (function `lot_availability`, callable without sign-in, returns only lot names and counts) and `database/visitor_pass_security_role.sql` (security officers can issue and extend passes).
- 13 Nov 2026: Driver view (`#/driver`) and Visitor passes tab. Checked the driver view without a session: the function returns the counts and the tables stay blocked. Added test pass `TST-9100` while testing.
- 13 Nov 2026: Re-tested review decisions with plate correction: corrected sample case TST-7332 to TST-1274 and allowed it. Checked every tab at 375 px wide and fixed the camera box overflowing on phones. `npm run build` passes.
- 16 Nov 2026: Python gate service, phase 1 (from `PYTHON_PROMPT.md`), in `python/`: FastAPI app with `GET /health`, `POST /check-plate` (typed plate and confidence, admin only) and a placeholder `POST /check-permission` that answers 501 until plate reading is built. The decision rules are in `app/rules.py`; 33 tests pass. Uses a Python 3.12 virtual environment in `python/.venv` (made with `uv`), because Python 3.15 is too new for the vision libraries. Settings go in `python/.env` (see `.env.example`). Added and applied `database/record_gate_check.sql` (function `record_gate_check`: saves a gate event and, for review or inspect, its open review in one step; only the service role can run it).
- 16 Nov 2026: Phase 1 checked live. With the secret key in `python/.env`, signed in as admin, `/check-plate` gave the right result for all 8 rules and saved 8 real gate events in Lot A (TST-1274 allow, TST-5000 deny, TST-12?4 review, TST-1275 review, TST-2233 inspect, TST-2507 deny, TST-2644 inspect, TST-9001 allow). The 4 review and inspect events got open reviews and appear in the Reviews tab; all 8 appear in Activity. These test events have no `[sample]` suffix, so the seed script does not remove them. The service's `/health` now reports when the publishable key is used by mistake.
- 16 Nov 2026: Python service phase 2, reading plates from photos. Installed CPU-only PyTorch, OpenCV, EasyOCR and Ultralytics (`requirements-vision.txt`). `app/plate_reader.py`: OpenCV decodes and shrinks the photo, YOLO finds the plate when a detector file is in `python/models/plate_detector.pt` (none yet, so EasyOCR reads the whole photo), OpenCV cleans the crop, EasyOCR reads it. Photos stay in memory only. A read like "TST 1274" or "TST-500O" is matched to the stored "TST-1274" / "TST-5000" when exactly one plate fits. `POST /check-permission` now works: photo in, decision out. `GET /mock-camera/capture` serves synthetic test photos when `MOCK_CAMERA=true` (off by default). `tests/make_test_images.py` draws 37 synthetic photos (6 plates × 6 variants + an empty road).
- 16 Nov 2026: Phase 2 results on the synthetic photos: 31/31 readable photos matched the right plate; all 6 heavy-blur photos read at confidence ≤ 0.27, so they become "review"; the empty road reads nothing and becomes "review". About 1.6 s to read a photo on this laptop's CPU, about 3.5 s for a whole check including Supabase. 39 tests pass. Not tested on real photos yet. Live test through the service, signed in as admin, saved 8 more test gate events in Lot B (TST-1274 ×2, TST-2233, TST-9001, TST-5000, TST-2644, TST-2507 blurred, and one unreadable).
- 16 Nov 2026: Added the YOLO plate detector: `python/models/plate_detector.onnx` (10 MB, not committed), the nano model `license-plate-finetune-v1n.onnx` from [morsetechlab/yolov11-license-plate-detection](https://huggingface.co/morsetechlab/yolov11-license-plate-detection), license AGPL-3.0, sha256 `693133A1…351D6` (full hash in `requirements-vision.txt`). Chose the ONNX file over the `.pt` file because a `.pt` file can run code when loaded. Added `onnxruntime` and `onnx`, and turned off Ultralytics' automatic package installs. With the detector: 31/31 readable test photos correct, a typical read about 0.3–0.6 s instead of 1.6 s, a whole check about 2.5 s. 39 tests pass. Live test saved 2 more test gate events in Lot A (TST-1274 allow, TST-2233 inspect).
- 16 Nov 2026: Added `hardware/ESP32_CAM_SETUP.md`: flashing the AI-Thinker ESP32-CAM with the CameraWebServer example and connecting it to the Gate tab.
- 13 Nov 2026: Added `PYTHON_PROMPT.md`, a step-by-step prompt for building the Python gate service in `python/`: FastAPI, the permit decision rules, plate reading (OpenCV, YOLO, EasyOCR), a mock camera for testing without hardware, the sensor endpoint, hardware notes and the forecast.
- 13 Nov 2026: Added `BUILD_PROMPT.md`, a step-by-step prompt for another assistant to build the storyboard screens (tabs, Gate, Activity, Reviews, Driver view, Visitor passes, Permits, Staff). It lists the three database changes those screens need.
- 13 Nov 2026: Added a "Set a new password" screen to `app/src/App.jsx`. It opens when a Supabase password-reset link is used, and saves the new password with `supabase.auth.updateUser`.
- 17 Nov 2026: Tested the Gate tab with this laptop's webcam. The browser captured photos, but the first permission check showed `Failed to fetch` because the Python service allowed only `http://localhost:3000`; the app may also run at `http://127.0.0.1:3000`. Updated `python/.env` so `CORS_ORIGINS` permits both loopback addresses, restarted the service, and confirmed preflight requests from both origins return 200. Subsequent laptop-camera checks reached `POST /check-permission` and returned 200. Both the web app and Python service were stopped after testing.
- 30 Nov 2026: Task 6 (implementation): first commit of the repository, notes and journey screenshots (review photos blurred); made the repository public; button labels, decision toast and focus ring fixes.
- 1 Dec 2026: Task 2: low-fidelity wireframes added after feedback. Review photos: the gate service deletes them after the decision or 30 days (`review_photos_and_delete.sql`).
- 8 Dec 2026: Task 5 feedback: unique lot names and a `permit_type` enum (`task5_feedback.sql`, applied), labelled ERD lines.
- 8 Dec 2026: Deployed the web app on Vercel. The driver view is now the default page; staff sign in at `#/signin`. Printable A4 driver sign with a QR code (`submissions/sign/`).
- 8 Dec 2026: Task 1 and 3 feedback: sponsor sign-off page, search time study and stakeholder check. Deliverables now live only under `submissions/`; local notes (`HANDOFF.md`, `BUILD_PROMPT.md`, `PYTHON_PROMPT.md`) are no longer in the repo.
- 8 Dec 2026: Task 7 (API): `/api` routes for staff actions with role checks, validation, one error format and a request log; three test accounts; `database/schema.sql` and `security.sql` copied from the live project; vehicles and permits made admin-only (`tighten_vehicle_policies.sql`, applied). 75 tests pass. API document `submissions/task7/api_documentation.pdf` (12 pages) with a hardware status and plan section.
- 8 Dec 2026: Recorded the Task 7 screencast and edited it (secrets blacked out, email blurred, tab switches cut, captions added). The edited copy is in `Task 7/`; the raw recording stays only on this laptop and must not be uploaded.
- 13 Dec 2026: Physical model plan in `hardware/model/`: printable board template (A2 or 9 A4 tiles, 8 bays, gate with camera, servo barrier and lights), controller layout, wire routes and a generated wire list (`wiring.md`), parts checklist, pin plan and power.
- 13 Dec 2026: Tried Lot A and Lot B at 4 spaces each for the model, then went back to 50 each (23 and 41 taken) the same day, because the course tasks use the 50-space lots. `database/model_lot_capacity.sql` is kept as an optional script for model demos only.
- 13 Dec 2026: Task 8 release v1.0.0. Ran 79 automated tests, 23 live API checks and 21 end-to-end/security checks (`python/tools/e2e_check.py`, new). Found and fixed DEF-01 (review notes limited to 500 instead of 2,000 characters in the API) and DEF-02 (API review queue not oldest first); logged DEF-03 to DEF-06 (OCR confidence on one clean photo, gate check 4.1–4.4 s vs 3 s, old UC numbers in Task 7, leaked-password protection off). Added `python/tools/backup_data.py` (backup taken: 434 rows) and `python/backups/` to `.gitignore`. Document `submissions/task8/release_v1.0.0.pdf`, `RELEASE_NOTES.md`, tag `v1.0.0`.
- 13 Dec 2026: Model template changed to cut-out pieces on 2 A4 sheets (`hardware/model/template_2xA4.pdf`): Lot A, gate and display base on sheet 1, Lot B and a layout plan on sheet 2; the ESP32 and power parts go on a bottom cardboard layer and are not printed. Wire list regenerated (22 runs, 22.2 m). Old A2 version moved to `hardware/model/a2_version/`. Added `plate_test_sheet.pdf` (4–10 mm letters) to find the plate size the camera reads.
- 14 Dec 2026: Bought the model parts; part tests 1–3 (board, IR sensors, lights) on the breadboard.
- 15–17 Dec 2026: Part tests 2b, 4, 5 and 6 passed (lights with sensors, servo down 90° / up 0°, LCD at 0x27, everything together). Final power layout: lights on the ESP32's 3V3 pin, sensors on an LD1117V33 regulator, servo and LCD on the 5 V adapter. Laser-cut cardboard files and change request CR-01.
- 18 Dec 2026: Manual barrier open (`POST /api/gate/manual-open`), violation reports (`/api/violations`, Violations tab, `database/violations.sql` not applied yet, photo retention 30 days), forecast (`GET /forecast`, `app/forecast.py`, panels on Driver and Overview), gate speed (plates and lot fetched during the photo), plate accuracy tools (`python/tools/plate_accuracy.py`), DFD (`submissions/dfd/`). 116 tests pass.
- 18 Dec 2026: Permit rules by lot and hour (from the project brief): new table `permit_type_lots` (`database/permit_type_lots.sql`, applied), gate rules choose the lot (`app/rules.py` `choose_lot`), the decision reason names the lot, `/device/gate/entry` and the Gate tab signal return `lot`, the model's LCD shows "Go to Lot B" (firmware needs re-uploading), Permits screen lists the rules. 101 tests pass.
- 17 Dec 2026: Documents: release v1.1 addendum (model test records, updated traceability rows, defects; `submissions/task8/release_v1.1_addendum.pdf`), Record of Changes (`submissions/change_requests/record_of_changes.pdf`), Task 7 API v1.1 note on the device routes (`submissions/task7/api_v1.1_device_routes.pdf`). The submitted v1.0.0 and Task 7 PDFs are unchanged.
- 17 Dec 2026: Lot controller firmware and gate service device routes. Lots set to 4 spaces each for the model (with approval). Web app review list and lot counts refresh live. Gate tab checks drive the model's gate; 1.5 s wait before the gate photo; deleting a review releases the gate; a retake replaces an unreadable check; the lot an allowed car parks in is recorded. System tests and defects in `hardware/tests/TEST_RECORDS.md`. 91 tests pass. MQTT replaced by HTTP in the notes.
