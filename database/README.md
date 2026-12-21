# Database

PostgreSQL on Supabase (project in Tokyo). Every script is plain SQL, runs as
one transaction where it changes several things, and is run in the Supabase
dashboard: **SQL Editor → New query → paste → Run**.

## Fresh setup (a new, empty Supabase project)

| Step | File | What it does |
|---|---|---|
| 1 | `schema.sql` | 6 enum types, 8 tables, keys, indexes, constraints (matches the Task 5 ERD) |
| 2 | `security.sql` | row-level security on every table, `private.has_role`, all policies (as of 8 Dec, before migration 10 below) |
| 2b | `tighten_vehicle_policies.sql` | vehicles and permits: admin only |
| 3 | `record_gate_check.sql` | function the gate service uses to save a check (and open a review) |
| 4 | `review_plate_correction.sql` | `decide_review`: allow/deny a review, correct the plate |
| 5 | `review_photos_and_delete.sql` | private `gate-photos` bucket, its policies, `delete_gate_events` |
| 6 | `driver_lot_availability.sql` | `lot_availability()` for the public driver page |
| 7 | `python/tools/seed_test_accounts.py` | three synthetic logins: admin, security, staff (needs `python/.env`; the sample visitor passes need a host account) |
| 8 | `seed_sample_data.sql` | Lot A and Lot B, and made-up sample data (plates start with `TST-`) |
| 9 | `permit_type_lots.sql` | permit rules by lot and hour (needs the lots from step 8) |
| 10 | `violations.sql` | violation reports |

This order was checked by reading the scripts; it has not been run on a new project yet.

## Migration history (changes applied to the live project, in order)

| # | Date | File | Change |
|---|---|---|---|
| 1 | 4 Nov 2026 | `match_erd.sql` | tables renamed/trimmed to match the ERD |
| 2 | Nov 2026 | `add_inspect_decision.sql` | `inspect` added to `gate_decision` |
| 3 | Nov 2026 | `record_gate_check.sql` | gate service save function |
| 4 | Nov 2026 | `visitor_pass_security_role.sql` | security officers may issue visitor passes |
| 5 | Nov 2026 | `driver_lot_availability.sql` | public lot counts for drivers |
| 6 | Nov 2026 | `review_plate_correction.sql` | `decide_review` with plate correction |
| 7 | Nov 2026 | `review_photos_and_delete.sql` | review photos and admin delete |
| 8 | 30 Nov 2026 | `hardening_constraints.sql` | unique plate, one review per event, time and count checks |
| 9 | 8 Dec 2026 | `task5_feedback.sql` | unique lot name, `permit_type` enum |
| 10 | 8 Dec 2026 | `tighten_vehicle_policies.sql` | vehicles/permits: admin only (matches the API) |
| 11 | 18 Dec 2026 | `permit_type_lots.sql` | permit rules by lot and hour (new table, its policies, 5 starting rules) |
| 12 | 18 Dec 2026 | `violations.sql` | violation reports (enum, table, policies) |

`demo_lot_capacity.sql` and `model_lot_capacity.sql` only change lot sizes.
`permit_type_lots.sql` and `violations.sql` are not folded into `schema.sql`/`security.sql`, so a
fresh setup runs them as steps 9 and 10. `schema.sql` and `security.sql` are the end result of
migrations 1 to 10.
