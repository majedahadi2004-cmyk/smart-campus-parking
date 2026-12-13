# Release notes

## v1.0.0 (13 December 2026), Task 8 integrated release

Live web app: https://smart-campus-parking-topaz.vercel.app (driver view; staff sign in at `#/signin`).
Gate service: documented local environment (see `submissions/task8/release_v1.0.0.pdf`, section 07).
Full test plan, results, traceability matrix and defect log: `submissions/task8/release_v1.0.0.pdf`.

**Integrated:** driver view, gate check from a photo, security review, activity, visitor passes, permits and staff accounts on the live Supabase database, with role checks on the server and row-level security in the database. Lots A and B have 50 spaces each.

**Tested (13 Dec 2026):** 79/79 automated tests, 23/23 live API checks (`python/tools/api_demo.py`), 20/21 end-to-end and security checks (`python/tools/e2e_check.py`), 6 acceptance tests by hand (3 not run).

**Fixed**
- DEF-01: `POST /api/reviews/{id}/decision` accepted notes of only 500 characters; now 2,000 as in FR-13, the screen and the database.
- DEF-02: `GET /api/reviews` listed cases by ID; now oldest first (FR-12).

**Added**
- `python/tools/e2e_check.py`: end-to-end, validation, access-control and storage checks against the live database; cleans up after itself.
- `python/tools/backup_data.py`: exports every table to `python/backups/` (ignored by Git) with row counts and checksums.
- 4 automated tests (DEF-01, DEF-02, FR-06, FR-09).
- Hardware model plan in `hardware/model/` (documents only; not built).

**Known issues**
- DEF-03 (minor): a clean synthetic photo of TST-1274 reads at 60% confidence and goes to review instead of allow. Workaround: security allows it.
- DEF-04 (major, NFR-01): a gate check takes about 4.1–4.4 s instead of under 3 s, mostly database round trips to the Supabase server.
- DEF-05 (docs): the Task 7 document uses older use-case numbers.
- DEF-06 (minor, security): Supabase leaked-password protection is off.
- Not built or not tested: entry/exit sensors (FR-16), password-reset email (FR-03), real (non-synthetic) plate photos, automated front-end tests, restore into a fresh project.

**Rollback:** Vercel → Deployments → promote the previous deployment; gate service: `git checkout <previous tag>` and restart; database: run the opposite migration or restore the last backup (see the PDF, section 08).
