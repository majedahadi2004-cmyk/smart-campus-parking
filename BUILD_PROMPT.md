# Build prompt: make the storyboard screens work

Copy everything below the line into the other model. It is written to stand on its own.

---

You are working on **Smart Campus Parking**, a CSCI490 senior project. Your job is to make every screen in the project's storyboard work in the web app, against the existing Supabase database. Work through the steps in order, and finish and check each step before starting the next.

## 1. Read these first

The project folder is `Senior Project` (an Obsidian vault). Everything you need is in it:

| Path | Why you need it |
|---|---|
| `Smart Campus Parking/README.md` | The single project note: status, database, rules, change log. Read all of it. |
| `Smart Campus Parking Deliverables.docx` | The storyboard (8 screens, flow map, empty/error/success states) and the 12 use cases. The screens are pictures; look at them. |
| `Smart Campus Parking/app/src/App.jsx` | Sign-in, set-new-password, profile check, parking overview. |
| `Smart Campus Parking/app/src/AdminGatePanel.jsx` | Camera panel, lot model, photo check timeline, recent gate decisions. |
| `Smart Campus Parking/app/src/styles.css` | All styling. Reuse its classes and colours. |
| `Smart Campus Parking/database/*.sql` | Schema change, `inspect` decision, sample data. |

## 2. Rules

- **Stack:** React 19 + Vite + `@supabase/supabase-js`, plain CSS in `styles.css`. Use npm. Do not add a UI library. Do not add a router package; switch screens with React state plus `location.hash`.
- **Run it:** `npm start` from the vault root, at http://localhost:3000. Supabase keys are in `app/.env.local`; never print, commit or change them.
- **Never** put a Supabase service-role or secret key in browser code.
- **Database changes:** do not change the database directly. Put each change in a new, re-runnable `.sql` file in `Smart Campus Parking/database/`, and tell the user to run it in the Supabase SQL Editor. Stop and wait until they confirm before building the screen that needs it.
- **Do not run `seed_sample_data.sql`** unless the user asks. It replaces the sample data.
- **Do not edit the Word deliverables.** They are submitted.
- **Design:** match the storyboard: green `#176b4b` theme, white cards, small uppercase eyebrow labels, pill tags for decisions, plates in a bordered box. Every screen must work at phone width.
- **Every screen needs four states:** loading, empty, error (with a "Try again" button), and loaded. Use the exact messages in section 6.
- **After each step:** run the app, check the screen in a browser as the right role, check the console has no errors, then add a dated line to the Change log at the bottom of `README.md` and update its "Current status" section.
- **If the storyboard and this prompt disagree, this prompt wins.** It records changes made after the storyboard was submitted.

## 3. What has changed since the storyboard

1. **50 spaces per lot**, not 5. Read `capacity` from the database; never hard-code it.
2. **A fourth gate decision, `inspect`**, was added. Everywhere the storyboard shows Allow / Deny / Review, the app must also handle Inspect.

| Decision | Meaning | Tag colour | Goes to the review queue |
|---|---|---|---|
| `allow` | Barrier opens | green (`.decision-allow`) | no |
| `deny` | Barrier stays down | red (`.decision-deny`) | no |
| `review` | Plate read was unclear; an officer checks the camera photo | amber (`.decision-review`) | yes |
| `inspect` | Plate matched, but an officer checks the car at the gate (suspended or expired permit, random spot check) | blue (`.decision-inspect`) | yes |

3. **Roles are `admin`, `staff` and `security`** (the storyboard only names admin and security).
4. **Permit status is `active`, `suspended` or `revoked`.** Where the use cases say "cancelled", use `revoked`.

## 4. What already works

- Screen 1 Sign in, including both error messages, plus a "Set a new password" screen that opens from a Supabase reset link.
- Screen 2 Parking overview: summary cards, recommendation (with ties), lot cards, refresh, updated time.
- Most of Screen 4: camera stream and snapshot settings, "Capture photo & check", photo check timeline, lot model with one bay per space. It currently sits at the bottom of the overview page for admins.
- A short "Recent gate decisions" list (newest 8).

There are **no tabs yet**: everything is one page. The camera, the permission-check service, the sensors and the barrier do not exist yet. Do not build them; make the screens work without them.

## 5. The database (Supabase, PostgreSQL)

Row-level security is on for every table. The browser signs in as the `authenticated` role, and policies check the user's row in `profiles`.

| Table | Columns |
|---|---|
| `profiles` | `user_id` (PK, = auth.users.id), `display_name`, `role` (`admin`/`staff`/`security`), `is_active` |
| `parking_lots` | `id`, `name` (unique), `capacity`, `occupied_count` (0..capacity), `is_active` |
| `vehicles` | `id`, `plate_number` (unique, 1–32 chars), `owner_id` (optional → profiles), `created_at` |
| `vehicle_permits` | `id`, `vehicle_id`, `permit_type` (text), `status` (`active`/`suspended`/`revoked`), `valid_from`, `valid_until` (dates, until ≥ from) |
| `visitor_passes` | `id`, `plate_number`, `valid_from`, `valid_until` (timestamps, until > from), `host_id` (→ profiles, required) |
| `sensor_events` | `id`, `lot_id`, `event_type` (`entry`/`exit`), `created_at` |
| `gate_events` | `id`, `plate_number`, `lot_id`, `decision` (`allow`/`deny`/`review`/`inspect`), `confidence` (0–1), `decision_reason`, `occurred_at`, `vehicle_id`, `permit_id`, `visitor_pass_id` |
| `security_reviews` | `id`, `gate_event_id` (unique), `reviewer_id`, `final_decision` (`allow`/`deny`), `notes` (≤ 2000 chars), `reviewed_at` |

A `security_reviews` row is **open** when `final_decision`, `reviewer_id` and `reviewed_at` are all null. A check constraint requires all three to be null together or set together.

**What each role can do today:**

| Table | Read | Insert | Update | Delete |
|---|---|---|---|---|
| `profiles` | own row; admin all | admin | admin | admin |
| `parking_lots` | admin, staff, security | admin | nobody | admin |
| `vehicles` | admin, staff, security | admin, staff | admin, staff | admin |
| `vehicle_permits` | admin, staff, security | admin, staff | admin, staff | admin |
| `visitor_passes` | admin, staff, security | admin, staff (host must be yourself) | admin, staff (host must be yourself) | admin |
| `sensor_events` | admin, security | nobody | nobody | nobody |
| `gate_events` | admin, security | nobody | nobody | nobody |
| `security_reviews` | admin, security | nobody | admin, security (reviewer must be yourself) | nobody |

People who are not signed in can read nothing.

**Sample data** is loaded: 2 lots, 12 vehicles and permits, 4 visitor passes, 200 gate events over 7 days, and one review per `review` or `inspect` event (some still open). All sample plates start with `TST-`, and sample gate-event reasons end with ` [sample]`. Strip that suffix when you show a reason.

**Only one account exists:** an admin. To test the security role you need a second account (step 9), or ask the user to create one in the Supabase dashboard.

## 6. Exact messages

| Where | State | Text |
|---|---|---|
| Sign in | error | Wrong email or password. Please try again. |
| Sign in | error | This account does not have an active staff profile. Ask your administrator for access. |
| Overview | error | Couldn't load parking lots. + Try again |
| Overview | empty | No parking lots have been added yet. |
| Overview | success | Refreshing… then Updated HH:MM |
| Driver | empty | No free spaces |
| Gate | success | ✔ Decision: ALLOW · barrier opening |
| Gate | error | Camera not reachable. Check the camera address in settings, then try again. + Try again |
| Review queue | empty | No reviews waiting. New ones appear here. |
| Review decision | success | ✔ Decision saved · Gate opening (or "· Barrier stays down" for Deny) |
| Activity | empty | No gate decisions have been recorded yet. |

## 7. Steps

### Step 1. App shell with tabs (all staff screens)

Split the single page into a shell with a shared top bar: wordmark on the left, tabs in the middle, "Name · Role" and Sign out on the right. The active tab has a pale green pill background.

| Tab | Admin | Security | Staff |
|---|---|---|---|
| Overview | ✓ | ✓ | ✓ |
| Gate | ✓ | | |
| Reviews | ✓ | ✓ | |
| Activity | ✓ | | |
| Visitor passes | ✓ | ✓ | ✓ |
| Permits | ✓ | | |
| Staff | ✓ | | |

Keep the current tab in `location.hash` so a reload stays on it. A user who opens a tab their role may not see goes back to Overview. Put each screen in its own file under `app/src/screens/`, and move shared pieces (decision tag, plate box, error banner, empty state) into `app/src/components/`.

**Done when:** the admin sees all tabs, switching tabs does not sign the user out or reload data needlessly, and the overview looks as it did before.

### Step 2. Screen 2, Parking overview

Keep what exists. Remove the admin gate panel from this page (it moves to the Gate tab). Make sure the "No free spaces" case shows no recommendation, and the error banner uses the exact text.

### Step 3. Screen 4 and 5, Gate tab (admin)

Move `AdminGatePanel` here. Layout: camera card on the left with **Capture and check** and **Camera settings**; live lot model with the lot selector on the right; photo check timeline under it.

Add the Screen 5 result card under the camera after each check: a card with a coloured left border, the decision tag, the plate, the reason in bold and a second line saying what happens:

| Decision | Second line |
|---|---|
| allow | Barrier opens. Entry recorded. |
| deny | Barrier stays down. The driver sees "Access denied". |
| review | Barrier stays down. Sent to a security officer. |
| inspect | Barrier stays down. A security officer will check the car. |

If the camera cannot be reached, show the red "Camera not reachable" banner with **Try again**, and save nothing. For UC-11, **Save** in camera settings must test the camera and show "Connected" or "Not connected", keeping the settings either way.

The camera and service do not exist yet, so the real check cannot succeed. Add a clearly labelled **Demo mode** switch in camera settings that, instead of calling the camera, shows a random result built from the existing sample data, without writing to the database. It must be off by default and say "Demo result, not saved".

**Done when:** each of the four result cards and the camera error can be seen, and the real path still sends the photo to the service address as before.

### Step 4. Screen 8, Activity tab (admin)

A table of gate events, newest first: Time, Decision tag, Plate, Reason, Lot. Load 50 at a time with a "Load more" button.

- Filter buttons: All, Allow, Deny, Review, **Inspect**.
- Date filter: Today, Yesterday, Last 7 days, or a chosen day. Filter in the query, using the browser's local day boundaries.
- Refresh every 6 seconds without losing the filter or scroll position.
- For `review` and `inspect` rows that have a decided review, show the outcome in the reason, like "Plate unclear → allowed by Rana". Join `security_reviews` and the reviewer's `display_name`.

**Done when:** each filter shows the right rows against the sample data, and an empty day shows the empty message.

### Step 5. Screen 6, Review queue (admin, security)

List open reviews: `security_reviews` rows with no `final_decision`, joined to their gate event, **oldest first**. Columns: Time, Photo, Plate read, Confidence (as a percent, amber), Reason, a decision tag (Review or Inspect), and an **Open** button. Show the count next to the title, and a Refresh button.

The app does not store photos, so show a grey placeholder with "No photo stored".

### Step 6. Screen 7, Review decision (admin, security)

Opened from the queue. Left: the photo placeholder with the capture time. Right: plate read (editable), read confidence, a "Possible match" box, a note box, and green **Allow** and red **Deny** buttons. A "← Back to reviews" link sits above.

- **Possible match:** look up `vehicles` by the plate text, with its permits, and `visitor_passes` valid now. Show for example "TST-1274 · staff permit valid until Jun 2027", or "No match found". Update it as the officer edits the plate.
- **Save:** update the review with `final_decision`, `notes`, `reviewer_id` = the signed-in user and `reviewed_at` = now. Guard against two officers deciding the same case by adding `final_decision is null` to the update's filter; if no row changes, say "Another officer already decided this case" and go back to the queue.
- Then show the dark confirmation toast and return to the queue after about 1.5 seconds.

**Needs a database change.** Nobody can update `gate_events`, so a corrected plate cannot be saved. Write `database/review_plate_correction.sql` that adds a `security definer` function `public.decide_review(review_id uuid, decision review_outcome, note text, corrected_plate text)` which checks `private.has_role(array['admin','security']::staff_role[])`, updates the open review, and updates the gate event's `plate_number` only when a corrected plate is given. Revoke execute from `anon` and `public`, grant it to `authenticated`, and set `search_path = ''`. Call it with `supabase.rpc`. Until the user has run the file, save the review with a plain update and keep the plate field read-only.

**Done when:** deciding a case removes it from the queue, and the Activity tab shows the outcome on that event.

### Step 7. Screen 3, Driver availability (phone, no sign-in)

Open at `#/driver`, with no sign-in and no staff top bar. Phone layout: "WHERE TO PARK NOW", a headline like "Go to Lot A", a green Recommended card ("27 of 50 spaces free"), a card listing each lot with a bar (green, or amber when 15% or less is free), a full-width Refresh button and "Updated 1 minute ago". Handle a tie ("Go to Lot A or Lot B") and no free space. Add a "Driver view" link on the sign-in page.

**Needs a database change.** People who are not signed in can read nothing. Write `database/driver_lot_availability.sql` that adds a `security definer` function `public.lot_availability()` returning only `name`, `capacity` and `occupied_count` for active lots, with `search_path = ''`, and grants execute to `anon` and `authenticated`. Do not add an `anon` policy on the table. Wait for the user to run it.

**Done when:** the screen loads in a private browser window with nobody signed in.

### Step 8. UC-08, Visitor passes

Not in the storyboard; design it to match. A list of passes with a status tag (Active, Upcoming, Expired), the plate, the start and end times and the host's name; filters for Active and All; and a **New pass** button that opens a form with plate, start time and end time.

- Save with `host_id` = the signed-in user. Upper-case and trim the plate.
- End before start: show an error and keep the form open.
- The plate already has an active pass: show that pass and offer **Extend** instead of creating a second one.

**Needs a database change.** The use case says the security officer issues passes, but today only admin and staff can insert or update them, and nobody but the host can update one. Write `database/visitor_pass_security_role.sql` that recreates the insert and update policies to include `security`. Keep the rule that the host is the signed-in user on insert. Wait for the user to run it.

### Step 9. UC-09, Permits (admin)

A search box for a plate, and a table of vehicles with their permits: plate, permit type, status tag, valid from, valid until.

- **Add vehicle:** plate only. If the plate exists, open that vehicle instead of failing on the unique constraint.
- **Add permit:** type (`student`, `faculty`, `staff`), valid from, valid until. Saved as `active`. Until before from: show an error.
- **Change status:** Suspend, Reactivate, and Cancel (sets `revoked`, with a confirm step). Show a permit whose `valid_until` has passed as "Expired", whatever its status.

No database change is needed.

### Step 10. UC-10, Staff (admin)

A table of profiles: name, email if available, role, Active or Inactive. The admin can change a role and set a profile inactive or active. Stop the admin from deactivating or demoting their own account.

**Adding a staff member cannot be done from the browser**, because creating a login needs the service-role key. Do not work around this. Build the list and the edit actions, and for **Add staff** show a short instruction panel: create the user in Supabase under Authentication → Users → Invite, then add the profile here by pasting the new user ID. Tell the user that a proper invite flow needs a Supabase Edge Function or the planned FastAPI service, and offer it as a later step.

### Step 11. Final check

1. `npm run build` finishes with no errors.
2. As admin, walk the storyboard flow: Sign in → Overview → Gate → result → Reviews → decide a case → Activity shows it.
3. As security (once a second account exists): only Overview, Reviews and Visitor passes show, and the other tabs cannot be reached by typing their hash.
4. The driver screen works signed out.
5. Each screen at 375 px wide.
6. Update `README.md`: "Source files", "Current status", "Next steps" and the Change log. List every `.sql` file you added and whether the user has run it.

## 8. What to hand back

When you finish, or whenever you stop for a database change, give the user:

- Which steps are done and checked, and how you checked them.
- Which `.sql` files are waiting to be run, in order.
- Anything you could not test, and why.
- Any place where you chose differently from the storyboard, and why.
