# Final presentation: timing plan and defense Q&A

## Time limit

The course guide ("Deliverable 7: Final presentation", *CSCI490 Semester Project Guide*) does not set a time in minutes. It says:

- Start with the live demo.
- Cover six talking points: what you built, architecture, technologies, what you tested, challenges, improvements.
- Week 14, lectures 27–28, "about three groups each".
- "Rehearse with a timer, keep a recorded backup of the demo."

**Plan: 15 minutes plus questions.** Ask Dr. Moussalem to confirm the slot. If it turns out to be 10 minutes, use the short column.

| # | Slide | Full (15 min) | Short (10 min) | Guide talking point |
|---|---|---|---|---|
| 1 | Title | 0:20 | 0:15 | |
| 2 | Live demo: run both scenarios (demo_script.md) | 5:50 | 4:30 | Demo |
| 3 | Problem and stakeholders | 0:40 | 0:20 | What you built |
| 4 | Review and solution | 0:40 | 0:20 | What you built |
| 5 | Charter objectives and scope | 0:50 | 0:30 | What you built |
| 6 | Use cases | 0:30 | 0:15 | What you built |
| 7 | Architecture | 0:50 | 0:35 | Architecture, technologies |
| 8 | Data model | 0:30 | 0:15 | Architecture |
| 9 | Implementation: the gate | 0:40 | 0:25 | What you built |
| 10 | Around the gate | 0:30 | skip | What you built |
| 11 | Security and privacy | 0:40 | 0:30 | |
| 12 | Testing and results | 1:00 | 0:45 | What you tested |
| 13 | Changes from the charter | 0:40 | 0:20 | Challenges |
| 14 | Impact and results | 0:20 | 0:15 | |
| 15 | Limitations and next steps | 0:30 | 0:20 | Challenges, improvements |
| 16 | Contribution and AI use | 0:20 | 0:15 | |
| 17 | References / questions | 0:10 | 0:10 | |
| | **Total** | **15:00** | **10:00** | |

**Rehearsal checklist**
- Do two full runs with a timer, the second one with the real model.
- Do one run where you switch to the backup video at slide 2. That switch should take under 20 seconds.
- Before presenting, add the model photo to slide 4: no people, no faces.

---

## Likely examiner questions

Each answer is short. Use the document named in brackets if they ask for evidence.

### Architecture and technical choices

**Why HTTP instead of MQTT, as the Tools Guide planned?**
- MQTT needs a broker as a fourth thing to run and secure.
- The gate service already validates sensor data and writes it to the database, so the controller posts counts to `POST /device/lots` over HTTP with a device key.
- There are six device routes with 12 automated tests. [Record of Changes #5; Task 7 API v1.1]

**Why Supabase/PostgreSQL instead of MySQL?**
- It is hosted on a free tier and includes sign-in, file storage and row-level security.
- Authorization lives in the database, not only in the app. [Record of Changes #4]

**Why does the gate tell the driver a lot instead of checking which lot they enter?**
- The model has one gate for both lots, so the gate cannot know which lot the car will choose.
- It sends the car to the open allowed lot with the most free spaces, and refuses if none is open.
- The bay sensors then record the lot the car really parked in, within 60 s. [Record of Changes #15]

**Why 4 bays per lot instead of 50?**
- The physical model has 4 bays per lot (8 IR sensors).
- The database capacity is set to 4 so the web app matches what the audience sees.
- `database/demo_lot_capacity.sql` sets both lots back to 50. Nothing in the code depends on the number. [Record of Changes #1–2]

**Why 8 bay sensors instead of 4 entry/exit sensors (CR-01)?**
- Entry and exit beams alone cannot tell which of two lots behind one gate a car used. A sensor per bay can.
- Cost rose from about USD 40–60 to about USD 84–89 plus board cutting. [CR-01]

**Why a plate reader with YOLO + EasyOCR?**
- YOLO (exported to ONNX) finds the plate region.
- EasyOCR reads the characters.
- Both run on a laptop CPU with no paid cloud service.
- A read below 0.70 confidence goes to review instead of being trusted.

**Why ridge regression for the forecast?**
- The inputs are day of week, hour and students scheduled from the timetable, so a small linear model fits.
- It is written in NumPy, so no extra library is needed.
- It beats the same-hour-last-week baseline: MAE 1.72 vs 2.05 spaces. [python/forecast/EVALUATION.md]

### Data

**Why is the forecast trained on synthetic data?**
- The system has run for weeks, not a semester, so there is too little real history. The brief names this risk and allows this fallback.
- The history is generated from a class timetable over 10 weeks. It was trained on 2,688 lot-hours and tested on the last 14 days (672 lot-hours).
- The accuracy is only proven on synthetic data. Next step: retrain on real `sensor_events`. [Record of Changes #18]

**What is personal data here, and who can see it?**
- Plates and gate photos.
- Gate events are readable only by admin and security (row-level security).
- The public driver page and the forecast show counts only.
- The controller and LCD never receive a plate.

**How long are photos kept?**
- Allow and deny photos are never stored.
- Review photos are deleted once decided, or after 30 days.
- Violation photos are deleted after 30 days.
- Metadata (EXIF/GPS) is removed when the photo is re-encoded.

### Authorization and validation

**How do you stop an officer faking a violation in someone else's name?**
- The violations insert policy requires `reported_by = auth.uid()`, so the database rejects any other name.
- The API also sets `reported_by` from the signed-in user's token (`staff.user_id`), not from the request body. [database/violations.sql]

**What stops a security officer changing permits?**
- Row-level security plus a role check on every `/api` route.
- Officers get 403 on permit and staff changes. There are automated tests for this (O5). [Task 8 release]

**How is the device authenticated?**
- With the `X-Device-Key` header, compared in constant time.
- With no key configured, the device routes return 503 (off), not open.

**Who can open the barrier by hand, and is it traceable?**
- Admin and security only.
- A reason of 3–200 characters is required.
- It is saved as an allow event, "Manual open by <name>: <reason>".

**What happens with a misread plate?**
- A misread never locks anyone out.
- An unclear read, only part of a known plate, or one character away from a known plate, goes to review.
- The driver sees PLEASE WAIT while security decides, retakes the photo or opens the barrier by hand.

### Testing, defects and results

**How many tests, and what do they cover?**
- 125 automated tests pass (pytest, 22 Dec). They cover the rules (including lot and hour rules), the REST API with role checks, the device routes and the forecast.
- Release v1.0.0 passed 122 of 123 automated and live checks (13 Dec).
- Hardware: 7/7 part tests pass, and 6 model system tests pass. HW-14 to HW-22 are not run yet.

**Why does the gate fail NFR-01 (under 3 s)?**
- Median 4.2 s over 77 logged checks on the model on 17 Dec (2.8 to 11.3 s; 4 were under 3 s), including the ESP32-CAM photo and reading on a laptop CPU.
- Each database call to the Supabase region costs about 0.33 s.
- On 18 Dec the plate list and lot lookup were moved to run during the photo. Database time before saving fell from 746 to 336 ms in a measurement, but only one full check is logged since then (4.25 s); 20 are needed (HW-22).
- Next: caching or a closer region. It is logged as DEF-04, open.

**What defects did you find on the hardware?**
- HW-D1: a deleted review left the gate on PLEASE WAIT. Fixed.
- HW-D2: an unreachable service slowed the bay lights. Fixed with a 1 s connect limit and 10 s back-off.
- HW-D3: lights all white on 5 V. Fixed by powering them from 3V3.
- HW-D4: the camera drops off Wi-Fi. Open; workaround is RST, next step a 5 V supply. [hardware/tests/TEST_RECORDS.md]

**Is the plate reader accurate?**
- Not measured yet on real photos.
- The tool is ready: `python/tools/plate_accuracy.py` with 100+ photos split into daylight and low light (O2).
- Only a dry run on synthetic images exists, so I do not claim a number.

**Is occupancy accurate to within 2 (O4)?**
- The manual count over 50 movements is not done yet. It is pending.

### Scope changes and project management

**Why add violations after the charter excluded fines and citations?**
- The Project 4 brief's final demo asks for security to record a violation with a photo. Fines stay out of scope: there is no money and no citation, just a report.
- It is recorded as Record of Changes #17 on 18 Dec.
- Impact: one new screen, three API routes and one new table, applied on 18 Dec after approval. The schedule is unchanged because it reuses the photo and role code.

**Why add lot and hour rules late?**
- The brief asks for rules by role, lot and time (PermitTypeLot), and the built system allowed any lot at any hour.
- It is recorded as Record of Changes #15, with one approved table and 10 new tests.

**Why add manual open?**
- The brief and storyboard have a security gate screen with manual open.
- Ethics: a misread must never lock anyone out. [Record of Changes #16]

**How did you manage the project alone?**
- Charter milestones by week.
- Every change logged (Record of Changes, 18 rows; CR-01 for the hardware).
- Git history: 68 commits since 30 Nov and a v1.0.0 release tag.
- Test records for each hardware step.

### Ethics and AI

**What ethical risks did you consider?**
- Plates as personal data: a stated purpose, restricted log, photo deletion, no tracking of drivers over time.
- Wrong refusals: a misread goes to a person, and there is a manual override.
- Test data only: `TST-` plates and synthetic accounts.

**How did you use AI?** Read the approved statement on slide 16 word for word:

> The project idea, the features, the screens, the permit and review rules, and the fixes and extensions made along the way are the student's. Claude (Anthropic) was used as a coding and writing assistant: it turned the student's instructions into code, ran the screens in a browser to take the screenshots, and laid out the documents. The student directed and reviewed every change, tested the app and is responsible for the content.

**Which parts can you explain without notes?** Be ready to walk through:
- `python/app/rules.py`: the decision order and `choose_lot`.
- `python/app/device.py`: the device key and the gate flow.
- The firmware states in `hardware/lot_controller/lot_controller.ino`: IDLE, SETTLING, OPEN, CLOSING, DENIED, WAITING, NO_LINK, REMOTE.
- One RLS policy.
