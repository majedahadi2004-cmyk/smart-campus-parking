# Live demo script: Smart Campus Parking (final presentation)

About 6 minutes. It runs on the physical model, the local gate service and the web app. Every plate is a made-up `TST-` test plate. Every account is a synthetic test account.

Plates checked read-only in the database on 18 Dec 2026:

| Plate | Permit | Valid | Lot and hour rule |
|---|---|---|---|
| TST-1685 | faculty, active | 14 Sep 2026 – 9 Sep 2027 | Lot A or B, any hour |
| TST-1411 | student, active | 14 Sep 2026 – 9 Sep 2027 | Lot B only, 07:00–22:00 |
| TST-1274 | staff, active | 14 Sep 2026 – 9 Sep 2027 | Lot A or B, 06:00–20:00 |
| TST-2644 | student, active but expired | ended 9 Oct 2026 | gives *inspect* (PLEASE WAIT) |

Lots are set to 4 spaces each for the model, and both read 0 taken on 18 Dec.

---

## 1. Setup checklist (30 minutes before)

- [ ] Laptop and model on the same Wi-Fi. Laptop at 192.168.1.56, controller at .54, camera at .53.
- [ ] Gate service running from `python/`:
      `.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000`
      Then open `http://localhost:8000/health`: the database and plate reader must both read ready.
- [ ] `SPOT_CHECK_RATE=0` in `python/.env`, so no random spot check turns an allow into PLEASE WAIT.
- [ ] Camera check: open `http://192.168.1.53/capture` and you should get a photo. If you don't, press RST on the ESP32-CAM (open defect HW-D4).
- [ ] Controller powered: the LCD shows free spaces, and all bay lights are green with no car on a sensor.
- [ ] Web app open and signed in. Sign in yourself; nobody else types the passwords.
      - Tab 1: admin or security account (Gate, Reviews, Activity, Violations).
      - Tab 2: staff account, to act as the visitor's host (Visitor passes).
      - Phone or a narrow window: the Driver page, no sign-in.
- [ ] **Violations step only:** `database/violations.sql` must already be applied in Supabase. It is not applied yet and needs your approval. If it is not applied, skip step B4 and say the table is waiting for approval.
- [ ] Plate cards printed: TST-1685, TST-1411, TST-2644 and one visitor plate. Plus a blank or bent card for the "unreadable" case.
- [ ] Bay cars: 4 toy cars ready to fill Lot B.
- [ ] Browser zoom set so the audience can read it. Close other tabs. Hide the bookmarks bar and the email address (see section 5).
- [ ] Backup video and screenshots open in a second window, ready to switch.

### Time-of-day caveats (campus time, Asia/Beirut)

- A student is allowed only 07:00–22:00, and only in Lot B. A staff permit is allowed only 06:00–20:00.
- **During the day** (normal class slot): show the student refusal by **filling Lot B** with 4 cars. The reason is "Every lot open to Student permits is full".
- **After 22:00 or before 07:00:** the student is refused even with Lot B empty, with "Student permits may not park at this hour (07:00-22:00)". Either refusal works for the demo, so say which one the audience sees.
- Faculty is allowed at any hour.
- With both lots equally free, the gate sends the faculty car to **Lot A**, because ties go in alphabetical order. If Lot B has more free spaces, it says Lot B instead. That is correct behaviour; explain it rather than resetting.

---

## 2. Scenario A: user scenario (about 3 minutes)

**A1. Faculty car admitted.**
1. Place the TST-1685 card at the entry beam and wait about 1.5 s for the car to settle.
2. Expected on the LCD: `APPROVED`, then `Go to Lot A`. The barrier lifts.
3. Activity (Tab 1) shows a new allow with "Plate matches an active permit - park in Lot A".

**A2. Count goes up.**
1. Park the car in a Lot A bay. The bay light turns red.
2. The LCD free count drops by 1.
3. Within about 5 s the web app shows Lot A at 1 of 4 taken.
4. Within 60 s of the allow, the Activity row records that the car parked in Lot A.

**A3. Driver page.**
1. On the phone, show the recommended lot and free spaces with no sign-in.
2. Show the forecast for the next hours.
3. Say clearly that the forecast is trained on synthetic history.

**A4. Visitor pass.**
1. In Tab 2 (staff host), open Visitor passes and add the visitor plate for a short window that starts now.
2. Put the visitor card at the gate: `APPROVED`, and the barrier lifts.
3. Optional: a pass outside its window is refused. Only show this if time allows.

## 3. Scenario B: exception and security scenario (about 3 minutes)

**B1. Student refused.**
1. Fill Lot B with 4 cars. During the day this is required; after 22:00 it is not needed.
2. Place the TST-1411 card at the gate.
3. Expected on the LCD: `DENIED`, and the barrier stays down.
4. Activity shows the reason ("full", or "may not park at this hour").
5. Point out that the LCD never shows the plate.

**B2. Expired permit waits for a person.**
1. Place the TST-2644 card at the gate. The LCD shows `PLEASE WAIT` (decision *inspect*).
2. In Tab 1, open Reviews. The case shows the photo, the read and the reason "Permit has expired - security check required".
3. Decide **deny** with a note. The LCD changes and the barrier stays down.

**B3. Unreadable plate.**
1. Hold the bent or blank card badly. The LCD shows `PLEASE WAIT` with "Plate read was unclear".
2. **Retake:** from the Gate tab, take a new photo with the card held straight. The new check replaces the unreadable one.
3. **Or manual open:** on Gate or Reviews, use Manual open and type a reason, for example "Visitor card damaged, checked by hand". The barrier lifts.
4. Activity shows "Manual open by <officer name>: <reason>". That is the audit trail.

**B4. Violation report.** Only if `violations.sql` has been applied.
1. Open Violations and enter the plate, type *wrong_lot*, the lot and a note. Attach a photo of the toy car, with no people in it.
2. The list shows the report with the officer's name.
3. Say: the database only accepts a report filed in your own name, and the photo is deleted after 30 days.

**Reset after the demo:** remove the cars from the bays. Delete the demo gate records from Activity if you want a clean log; this is admin only.

---

## 4. If something fails

| Failure | What to do |
|---|---|
| Camera returns no photo (HW-D4) | Press RST on the ESP32-CAM and wait 10 s. If it is still down, the gate shows `NO CONNECTION` and stays shut, which is the safe default, so say so. Then switch to the backup video for the gate steps. The rest of the demo still works live: the Driver page, visitor passes, reviews and manual open. |
| Gate service not reachable | Restart uvicorn. The controller shows `NO CONNECTION` and the barrier stays shut. The bay lights keep working (HW-D2 fix). Use the backup video for the gate steps. Driver counts still show from the database. |
| Wi-Fi down | Switch to the backup video and screenshots. Do not debug live for more than 30 seconds. |
| Wrong lot shown | Check the free counts. The gate chooses the allowed lot with the most free spaces, so this is expected behaviour. |
| Unexpected PLEASE WAIT on an allow | Check that `SPOT_CHECK_RATE` is 0, then decide the review as allow. |

## 5. Backup recording: shot list

Record the day before, on the same setup, in one take per scenario. Keep each clip under 90 s.

1. Wide shot of the model: board, gate, LCD and lights. No people and no faces; hands are fine.
2. A1–A2: the faculty card at the gate, the LCD close-up (APPROVED / Go to Lot A), the barrier, parking, and the light turning red.
3. Screen: Overview or Driver page with the count changing and the forecast chart.
4. A4: the host creating a visitor pass, then the visitor card admitted.
5. B1: Lot B full, the student card, and DENIED on the LCD with the reason in Activity.
6. B2: the expired card on PLEASE WAIT, then the review screen and the deny decision.
7. B3: the unreadable card, retake, then manual open with the reason, and the Activity row naming the officer.
8. B4: the violation report (only once the table exists).
9. Screenshots of each key screen as PNG, in case the video cannot play.

**Privacy before you export:**
- Blur or black out the signed-in email.
- Blur any keys, `.env` contents and the Supabase dashboard.
- Blur the Wi-Fi name and password, if they are on screen.
- No faces and no personal photos.
- Only `TST-` plates appear.
- The `screencast-redaction` skill can do the blurring.
