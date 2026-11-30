# Build prompt: the Python gate service (plate reading and permit checks)

Copy everything below the line into the other model. It is written to stand on its own.

---

You are working on **Smart Campus Parking**, a CSCI490 senior project. The web app and the database are finished. Your job is to build the **Python server** that reads a license plate from a gate photo, checks it against permits and visitor passes, saves the result, and answers the web app. Work through the phases in order. Finish and check each phase before starting the next, and stop where a phase says to wait for the user.

## 1. Read these first

The project folder is `Senior Project`. Read these before writing code:

| Path | Why you need it |
|---|---|
| `Smart Campus Parking/README.md` | The single project note: status, database, rules, change log. Read all of it. |
| `Smart Campus Parking Tools Guide.docx` | The tools the project committed to (listed in section 3). |
| `Smart Campus Parking Deliverables.docx` | Use cases UC-04 (gate entry), UC-05 (capture plate), UC-06 (review) and UC-07 (sensors). |
| `Smart Campus Parking/app/src/screens/Gate.jsx` | The web screen that calls your service. Its request and response are your contract. |
| `Smart Campus Parking/database/*.sql` | The schema, the `inspect` decision, the sample data and the existing functions. |
| `Smart Campus Parking/python/` | Empty. All Python code, its dependency file and its notes go here. |

## 2. What exists today

- **Web app** (React + Vite) at http://localhost:3000, started with `npm start` from the vault root. All staff screens work. The **Gate** tab has a "Capture and check" button that fetches a photo from a camera URL and posts it to a permission-check URL. Neither URL points at anything yet, so today the tab only works in its Demo mode.
- **Database** in Supabase (PostgreSQL) with row-level security on every table. It holds sample data: every sample plate starts with `TST-`, and sample gate-event reasons end with ` [sample]`.
- **No hardware yet.** There is no ESP32-CAM, no sensor, no barrier. Build everything so it can be run and tested on a laptop without them.

## 3. Tools to use

These come from the project's Tools Guide. Use them; do not swap in alternatives without asking the user.

| Tool | Use it for |
|---|---|
| Python + FastAPI | The server API, the permit rules and the gate decision |
| OpenCV | Decoding the photo and preparing it (resize, grayscale, contrast, crop) |
| YOLO (Ultralytics) | Finding the plate area in the photo |
| EasyOCR | Reading the letters and numbers on the cropped plate, with a confidence score |
| scikit-learn | The hourly occupancy forecast (last phase) |
| MQTT | Sensor counts from the lot devices (later; start with plain HTTP) |
| Supabase (PostgreSQL) | The database. The Tools Guide says MySQL, but the project moved to Supabase |

Also allowed: `uvicorn`, `python-multipart`, `supabase` (the Python client) or `httpx`, `pydantic-settings`, `pytest`.

**Python version:** the machine has Python 3.15. PyTorch, Ultralytics and EasyOCR may not have builds for it. Check first. If they don't install, create the virtual environment with a version they support (for example 3.12) and write the version you used in `python/README` notes inside the main README. Keep the environment in `python/.venv`, which Git must ignore.

## 4. Rules

- **Secrets.** The service needs the Supabase **service-role key** to save gate events. Ask the user to put it in `python/.env` themselves. Never print it, never commit it, never put it in the web app, and never ask the user to paste it in chat. Add `python/.env` to `.gitignore` and provide `python/.env.example` with empty values.
- **Database changes.** Do not change the database directly. Put each change in a new, re-runnable `.sql` file in `Smart Campus Parking/database/`, tell the user to run it in the Supabase SQL Editor, and wait until they confirm.
- **Do not run `seed_sample_data.sql`.** It replaces the sample data.
- **Photos are not stored.** Keep the image in memory only, and never write it to disk or to the database (privacy rule from the proposal). Do not log plate photos.
- **Security is on the server.** Every endpoint must check who is calling. Hiding a button in the browser is not security.
- **Do not edit the Word deliverables or the web app's screens**, except the one setting named in Phase 3.
- **After each phase:** run the tests, try the endpoint for real, then add a dated line to the Change log in `README.md` and update its "Current status" and "Camera and permission-check service" sections.

## 5. The contract with the web app

The Gate tab sends:

```
POST <permission check URL>
Authorization: Bearer <the signed-in user's Supabase access token>
Content-Type: multipart/form-data
  image   the photo (JPEG)
  lot_id  optional, the UUID of the lot the gate belongs to
```

Your service answers with JSON:

| Field | Required | Meaning |
|---|---|---|
| `decision` | yes | `allow`, `deny`, `review` or `inspect` |
| `plate_number` | no | The plate text that was read |
| `confidence` | no | 0 to 1 |
| `decision_reason` | no | Short reason, shown to the admin |
| `gate_event_id` | no | The ID of the saved gate event |

Other requirements:

- **CORS:** allow `http://localhost:3000` (make the list a setting).
- **Who may call it:** only a signed-in user whose `profiles` row is active with role `admin`. Check the token with Supabase, then check the profile. Answer 401 for a missing or bad token and 403 for the wrong role.
- **Errors:** answer with a clear JSON `detail` message and the right status code. A photo that is not an image is 400.

## 6. The database

| Table | Columns |
|---|---|
| `profiles` | `user_id` (= auth.users.id), `display_name`, `role` (`admin`/`staff`/`security`), `is_active` |
| `parking_lots` | `id`, `name`, `capacity`, `occupied_count` (0..capacity), `is_active` |
| `vehicles` | `id`, `plate_number` (unique), `owner_id`, `created_at` |
| `vehicle_permits` | `id`, `vehicle_id`, `permit_type`, `status` (`active`/`suspended`/`revoked`), `valid_from`, `valid_until` (dates) |
| `visitor_passes` | `id`, `plate_number`, `valid_from`, `valid_until` (timestamps), `host_id` |
| `sensor_events` | `id`, `lot_id`, `event_type` (`entry`/`exit`), `created_at` |
| `gate_events` | `id`, `plate_number`, `lot_id`, `decision`, `confidence` (0–1), `decision_reason`, `occurred_at`, `vehicle_id`, `permit_id`, `visitor_pass_id` |
| `security_reviews` | `id`, `gate_event_id` (unique), `reviewer_id`, `final_decision`, `notes`, `reviewed_at` |

Facts that matter to you:

- Browser users cannot insert into `gate_events`, `security_reviews` or `sensor_events`, and cannot update `parking_lots`. Only your service can, using the service-role key.
- Every `review` and `inspect` gate event must get **one open** `security_reviews` row (all of `final_decision`, `reviewer_id`, `reviewed_at` null). That row is what puts the case in the app's Reviews tab.
- Plates are stored upper-case, like `TST-1274`. Decide one normal form (upper-case, trimmed, single spaces) and use it for both reading and matching.
- `sensor_events` has no de-duplication key. Add one when you build the sensor endpoint (Phase 4).

## 7. The decision rules

Write these as one pure function that takes the plate, the confidence and the database lookups, and returns the decision, the reason and the links. It must be testable without a camera or a database. Check the rules in this order:

| # | Situation | Decision | Reason text | Links saved |
|---|---|---|---|---|
| 1 | No plate found, or confidence below the threshold (setting, default 0.70) | `review` | Plate read was unclear | none |
| 2 | A visitor pass for the plate is valid right now | `allow` | Plate matches a valid visitor pass | pass |
| 3 | Vehicle found, permit `active` and today is within its dates | `allow` | Plate matches an active permit | vehicle, permit |
| 4 | Vehicle found, permit `revoked` | `deny` | Permit has been revoked | none |
| 5 | Vehicle found, permit `suspended` | `inspect` | Permit is suspended - security check required | vehicle, permit |
| 6 | Vehicle found, permit past its end date | `inspect` | Permit has expired - security check required | vehicle, permit |
| 7 | No exact match, but exactly one registered plate differs by one character | `review` | No clear match - possible plate <that plate> | none |
| 8 | Nothing matches | `deny` | No permit or visitor pass found | none |

Details:

- A vehicle can have several permits. Use the best one: an active, in-date permit wins over everything else; otherwise use the most recent.
- Denied events save no vehicle, permit or pass link (a rule in the ERD).
- **Random spot check:** a setting, default 0 (off). When set, that share of rule-3 allows become `inspect` with the reason "Random security spot check", keeping the vehicle and permit links.
- Real events must **not** end with ` [sample]`.

## 8. Phases

### Phase 1. Service skeleton and the rules, with no camera

1. Create `python/` layout: `app/main.py`, `app/settings.py`, `app/auth.py`, `app/rules.py`, `app/db.py`, `tests/`, `requirements.txt`, `.env.example`.
2. Settings from `python/.env`: Supabase URL, service-role key, allowed CORS origins, confidence threshold, spot-check rate.
3. `GET /health` returns `{"status": "ok"}` with no sign-in.
4. Token check and admin check, as in section 5.
5. The rules function from section 7, with a `pytest` test for every row of the table, the "several permits" case and the spot check.
6. Saving a result. A gate event and its review row must be saved together or not at all, so write `database/record_gate_check.sql`: a function that inserts the gate event and, for `review` or `inspect`, the open review row, and returns the event ID. Only the service role may run it (revoke it from `public`, `anon` and `authenticated`). **Stop and ask the user to run the file and to add the service-role key to `python/.env`.**
7. `POST /check-plate`: the same answer as the real endpoint, but it takes a typed `plate_number`, a `confidence` and an optional `lot_id` as JSON, with no photo. This lets the rules be tested end to end before any image work.

**Done when:** the tests pass; `/check-plate` with `TST-1274` at 0.95 answers `allow`; an unknown plate answers `deny`; a low confidence answers `review`; and each call shows up in the web app's Activity tab, with `review` and `inspect` cases in the Reviews tab. Tell the user which test events you created.

### Phase 2. Reading the plate from a photo

Build `app/plate_reader.py` with one function: image bytes in, plate text and confidence out.

1. **OpenCV:** decode the bytes; reject anything that is not an image; limit the size (for example the longest side to 1280 px).
2. **YOLO:** find the plate. The stock YOLO models do not know license plates, so you need plate-detection weights. Find an openly licensed license-plate detector, tell the user where it comes from and its license, and **ask before downloading it**. Keep the weights file out of Git. If no plate is found, fall back to running OCR on the whole photo.
3. **OpenCV again:** crop the plate with a small margin, convert to grayscale, improve contrast and scale it up before reading.
4. **EasyOCR:** read the crop, restricted to capital letters, digits and the dash. Join the pieces left to right, apply the normal form from section 6, and use the lowest piece confidence as the confidence.
5. Load the YOLO and EasyOCR models **once** when the service starts, not on every request. Run on the CPU; do not require a GPU.
6. No plate text at all means plate `""` and confidence 0, which the rules turn into `review` (UC-05, 4a).

Test images: there are no real photos yet. Write a small script that draws synthetic plate images (white plate, dark text such as `TST-1274`, on a plain car-coloured background, with some blur and rotation variants) into `python/tests/images/`. Use plates from the sample data so the results can be checked against the database.

Then add the real endpoint, `POST /check-permission`, exactly as section 5 describes: read the photo, apply the rules, save, answer.

**Done when:** the synthetic images are read correctly in tests; a blurred image gives a low confidence and a `review`; and the time for one check on the user's laptop is reported. Say honestly how well it reads: synthetic plates are easier than real ones.

### Phase 3. End to end in the web app, without hardware

1. Add a **mock camera** to the service, on only when a setting enables it: `GET /mock-camera/capture` returns one of the test images at random as a JPEG, with CORS for the app. It stands in for the ESP32-CAM's `/capture` address.
2. In `app/.env.local`, set `VITE_PERMISSION_CHECK_URL` to the service's `/check-permission` address. This is the one web-app setting you may change. Tell the user to enter the mock camera address as the Snapshot URL in the Gate tab's Camera settings, with Demo mode off.
3. Run both servers and press **Capture and check** in the Gate tab.

**Done when:** the Gate tab shows the photo, the plate, the timeline and the result card; the event appears in Activity; a `review` result appears in Reviews and can be decided there. Document how to start the service (one command) in the README, next to `npm start`.

### Phase 4. Lot sensors (UC-07)

1. `database/record_sensor_event.sql`: add a de-duplication key column to `sensor_events` (unique, optional), and a function that saves the event and moves the lot's `occupied_count` up or down by one in the same step, never below 0 or above `capacity`. It returns whether the count was clamped. Service role only. **Stop for the user to run it.**
2. `POST /sensor-events`: body with `lot_id`, `event_type` (`entry` or `exit`) and an `event_id` for de-duplication. Devices are not people, so protect it with a device key from `python/.env`, sent in a header. A repeated `event_id` must not count twice.
3. A small script that sends a few entry and exit events, to stand in for the sensors.

**Done when:** sending an entry raises the lot's count in the web app's Overview after a refresh, an exit lowers it, a repeat is ignored, and a full lot stays at capacity.

MQTT comes after this works over HTTP: a small subscriber that receives the same message and calls the same function. Only build it when the user has a broker and devices to test with.

### Phase 5. Hardware hand-off notes

Do not write firmware unless the user asks. Write a short section in the README that tells whoever builds the hardware exactly what to do:

- **ESP32-CAM:** serve a JPEG at `/capture` and an MJPEG stream at `:81/stream`, allow requests from the web app's address, and stay on the same network as the laptop.
- **Sensors (ESP32 + HC-SR04 or IR):** post to `/sensor-events` with the device key and a unique `event_id` for each car.
- **Barrier (servo):** how the ESP32 learns the decision. Propose the simplest design (the ESP32 asks the service for the latest decision for its gate) and wait for the user to choose before building anything.
- **After a review:** an officer's Allow in the app should also open the barrier. Note this as an open design question.

### Phase 6. Occupancy forecast (scikit-learn)

Only start when the user asks, and only once there is real sensor data. The sample data is random, so a forecast trained on it would mean nothing; say so. Plan: build hourly counts per lot from `sensor_events`, train a simple model on hour of day and day of week, and expose `GET /forecast?lot_id=`. Use counts only and never track individual plates (privacy rule from the proposal).

## 9. What to hand back

Whenever you stop, give the user:

- Which phases are done, and how you checked each one (test results, real calls, what the web app showed).
- Which `.sql` files are waiting to be run, in order, and what the user must put in `python/.env`.
- Every test row you added to the database, so it can be removed.
- How well the plate reader really works, with numbers, and what it has not been tested on (real photos, night, angles).
- Anything you chose differently from this prompt, and why.
