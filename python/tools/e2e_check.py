r"""Task 8: end-to-end, integration and security checks against the running
service and the real Supabase project.

    .venv\Scripts\python -m uvicorn app.main:app --port 8000      (first window)
    .venv\Scripts\python tools\e2e_check.py                       (second window)

Signs in as the three synthetic test accounts, sends real photos through the
gate check, decides the review as security, checks what each role (and an
anonymous visitor) can read, then deletes the gate events it made.
Tokens, passwords and keys are never printed. Results go to
logs/e2e_results.json for the Task 8 test record.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.settings import get_settings  # noqa: E402
from tools.api_demo import sign_in  # noqa: E402

API = "http://localhost:8000"
IMAGES = Path(__file__).resolve().parent.parent / "tests" / "images"
S = get_settings()
REST = S.supabase_url.rstrip("/")
results: list[dict] = []


def record(tc: str, title: str, expected: str, actual: str, ok: bool, ms: float | None = None) -> None:
    results.append({"tc": tc, "title": title, "expected": expected, "actual": actual, "ok": ok,
                    **({"millis": round(ms)} if ms is not None else {})})
    print(f"{'PASS' if ok else 'FAIL'}  {tc:<7} {title}\n        expected: {expected}\n        actual:   {actual}")


def rest(path: str, token: str | None, params: dict | None = None, method: str = "GET", json_body=None):
    headers = {"apikey": S.supabase_publishable_key}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.request(method, f"{REST}{path}", headers=headers, params=params, json=json_body, timeout=30)


def photo_check(token: str, image: str, lot_id: str | None):
    files = {"image": (image, (IMAGES / image).read_bytes(), "image/jpeg")}
    data = {"lot_id": lot_id} if lot_id else {}
    t0 = time.perf_counter()
    r = httpx.post(f"{API}/check-permission", headers={"Authorization": f"Bearer {token}"}, files=files, data=data, timeout=60)
    return r, (time.perf_counter() - t0) * 1000


def main() -> None:
    admin, _ = sign_in("admin")
    security, _ = sign_in("security")
    staff, _ = sign_in("staff")
    made: list[str] = []
    started = datetime.now(timezone.utc)

    h = httpx.get(f"{API}/health", timeout=10).json()
    record("TC-INT-01", "Gate service is up with the plate reader and the database",
           "status ok, plate reader on, database configured", f"{h}",
           h.get("status") == "ok" and h.get("plate_reader") != "off" and h.get("database") == "configured")

    # Driver view (no sign-in)
    r = rest("/rest/v1/rpc/lot_availability", None, method="POST", json_body={})
    lots = r.json() if r.status_code == 200 else []
    record("TC-E2E-01", "Driver (no sign-in) gets free spaces per lot",
           "200, Lot A and Lot B with capacity 50 and counts, no personal data",
           f"{r.status_code}, {lots}", r.status_code == 200 and len(lots) == 2
           and all(set(l) == {"name", "capacity", "occupied_count"} and l["capacity"] == 50 for l in lots))

    lot_rows = rest("/rest/v1/parking_lots", admin, {"select": "id,name", "name": "eq.Lot A"}).json()
    lot_a = lot_rows[0]["id"] if lot_rows else None

    # Gate check with real photos
    r, ms = photo_check(admin, "TST-1274__clean.jpg", lot_a)
    body = r.json() if r.status_code == 200 else {}
    if body.get("gate_event_id"):
        made.append(body["gate_event_id"])
    record("TC-E2E-02", "Photo of a car with an active permit at Lot A gate",
           "200, decision allow, plate TST-1274, under 3 s (NFR-01)",
           f"{r.status_code}, {body.get('decision')}, {body.get('plate_number')}, confidence {body.get('confidence')}, read {body.get('read_millis')} ms, total {ms:.0f} ms",
           r.status_code == 200 and body.get("decision") == "allow" and body.get("plate_number") == "TST-1274" and ms < 3000, ms)

    t0 = time.perf_counter()
    r = httpx.post(f"{API}/check-plate", headers={"Authorization": f"Bearer {admin}"},
                   json={"plate_number": "tst 1274", "confidence": 0.95, "lot_id": lot_a}, timeout=60)
    ms = (time.perf_counter() - t0) * 1000
    body = r.json() if r.status_code == 200 else {}
    if body.get("gate_event_id"):
        made.append(body["gate_event_id"])
    record("TC-E2E-02b", "Same car with a clear plate read (typed check, 95% confidence)",
           "200, decision allow for TST-1274 (the permit rule, without OCR)",
           f"{r.status_code}, {body.get('decision')}, {body.get('plate_number')}, {body.get('decision_reason')}, {ms:.0f} ms",
           r.status_code == 200 and body.get("decision") == "allow" and body.get("plate_number") == "TST-1274", ms)

    r, ms = photo_check(admin, "TST-2507__clean.jpg", lot_a)
    body = r.json() if r.status_code == 200 else {}
    if body.get("gate_event_id"):
        made.append(body["gate_event_id"])
    record("TC-E2E-03", "Photo of a car whose permit was cancelled",
           "200, decision deny with a reason", f"{r.status_code}, {body.get('decision')}, {body.get('decision_reason')}, {ms:.0f} ms",
           r.status_code == 200 and body.get("decision") == "deny", ms)

    r, ms = photo_check(admin, "TST-2233__heavy-blur.jpg", lot_a)
    review_body = r.json() if r.status_code == 200 else {}
    review_event = review_body.get("gate_event_id")
    if review_event:
        made.append(review_event)
    record("TC-E2E-04", "Blurred photo goes to a security officer",
           "200, decision review (confidence below 70%)",
           f"{r.status_code}, {review_body.get('decision')}, confidence {review_body.get('confidence')}, {ms:.0f} ms",
           r.status_code == 200 and review_body.get("decision") == "review", ms)

    time.sleep(4)  # the review photo is saved after the answer is sent
    ev = rest("/rest/v1/gate_events", admin, {"select": "id,decision,photo_path", "id": f"eq.{review_event}"}).json()
    path = ev[0].get("photo_path") if ev else None
    record("TC-SEC-01", "Review photo is kept, in private storage only",
           "gate event has a photo path", f"photo_path = {path}", bool(path))
    pub = httpx.get(f"{REST}/storage/v1/object/public/gate-photos/{path}", timeout=20) if path else None
    anon = httpx.get(f"{REST}/storage/v1/object/gate-photos/{path}", headers={"apikey": S.supabase_publishable_key}, timeout=20) if path else None
    record("TC-SEC-02", "Review photo cannot be opened without signing in",
           "public link and anonymous download both refused (not 200)",
           f"public link {pub.status_code if pub else '-'}, anonymous download {anon.status_code if anon else '-'}",
           bool(pub is not None and pub.status_code != 200 and anon.status_code != 200))

    # Security decides the review
    open_cases = httpx.get(f"{API}/api/reviews?status=open", headers={"Authorization": f"Bearer {security}"}, timeout=30)
    queue = open_cases.json() if open_cases.status_code == 200 else []
    case = next((c for c in queue if (c.get("gate_events") or {}).get("id") == review_event), None)
    times = [(c.get("gate_events") or {}).get("occurred_at") or "" for c in queue]
    record("TC-E2E-05", "Security sees the new case in the review queue, oldest first",
           "200, the case for the blurred photo is listed, cases ordered oldest first",
           f"{open_cases.status_code}, {len(queue)} open cases, found = {case is not None}, oldest first = {times == sorted(times)}",
           open_cases.status_code == 200 and case is not None and times == sorted(times))
    review_id = (case or {}).get("id", "00000000-0000-0000-0000-000000000000")
    d1 = httpx.post(f"{API}/api/reviews/{review_id}/decision", headers={"Authorization": f"Bearer {security}"},
                    json={"decision": "allow", "corrected_plate": "TST-2233", "note": "Task 8 test: plate checked by eye. " + "x" * 1500}, timeout=30)
    record("TC-E2E-06", "Security corrects the plate, writes a 1,535-character note and allows the car",
           "200, decision saved", f"{d1.status_code}, {str(d1.json())[:160]}", d1.status_code == 200)
    d2 = httpx.post(f"{API}/api/reviews/{review_id}/decision", headers={"Authorization": f"Bearer {security}"},
                    json={"decision": "deny"}, timeout=30)
    record("TC-E2E-07", "The same case cannot be decided twice", "409", f"{d2.status_code}", d2.status_code == 409)

    # Activity (admin) and role limits on the data itself (row-level security)
    ids = ",".join(made)
    a = rest("/rest/v1/gate_events", admin, {"select": "id,decision", "id": f"in.({ids})"})
    record("TC-E2E-08", "Admin activity shows every decision just made",
           f"200 and {len(made)} gate events", f"{a.status_code}, {len(a.json()) if a.status_code == 200 else '-'} events",
           a.status_code == 200 and len(a.json()) == len(made))
    st = rest("/rest/v1/gate_events", staff, {"select": "id", "id": f"in.({ids})"})
    record("TC-SEC-03", "Staff cannot read gate events directly from the database",
           "0 rows (row-level security)", f"{st.status_code}, {len(st.json()) if st.status_code == 200 else '-'} rows",
           st.status_code in (200, 401, 403) and (st.status_code != 200 or len(st.json()) == 0))
    an = rest("/rest/v1/vehicles", None, {"select": "plate_number", "limit": "5"})
    record("TC-SEC-04", "Anonymous visitor cannot read vehicles", "0 rows or refused",
           f"{an.status_code}, {len(an.json()) if an.status_code == 200 else '-'} rows",
           an.status_code != 200 or len(an.json()) == 0)
    an2 = rest("/rest/v1/profiles", None, {"select": "display_name", "limit": "5"})
    record("TC-SEC-05", "Anonymous visitor cannot read staff profiles", "0 rows or refused",
           f"{an2.status_code}, {len(an2.json()) if an2.status_code == 200 else '-'} rows",
           an2.status_code != 200 or len(an2.json()) == 0)

    # Failing validation and role-based access on the gate check
    bad = httpx.post(f"{API}/check-permission", headers={"Authorization": f"Bearer {admin}"},
                     files={"image": ("notes.txt", b"this is not a photo", "text/plain")}, timeout=30)
    record("TC-VAL-01", "A file that is not a photo is refused", "400 with a message",
           f"{bad.status_code}, {str(bad.json())[:120]}", bad.status_code == 400)
    bad_lot = httpx.post(f"{API}/check-plate", headers={"Authorization": f"Bearer {admin}"},
                         json={"plate_number": "TST-1274", "confidence": 0.9, "lot_id": "not-a-lot"}, timeout=30)
    record("TC-VAL-02", "A wrong lot ID is refused", "400", f"{bad_lot.status_code}", bad_lot.status_code == 400)
    for tc, who, tok in (("TC-RBAC-01", "staff", staff), ("TC-RBAC-02", "security", security)):
        rr = httpx.post(f"{API}/check-plate", headers={"Authorization": f"Bearer {tok}"},
                        json={"plate_number": "TST-1274", "confidence": 0.9}, timeout=30)
        record(tc, f"{who.capitalize()} cannot run a gate check (admin only)", "403", f"{rr.status_code}", rr.status_code == 403)
    rr = httpx.post(f"{API}/check-plate", json={"plate_number": "TST-1274", "confidence": 0.9}, timeout=30)
    record("TC-RBAC-03", "No sign-in cannot run a gate check", "401", f"{rr.status_code}", rr.status_code == 401)

    # Clean up the test gate events (FR-17)
    dl = rest("/rest/v1/rpc/delete_gate_events", admin, method="POST", json_body={"event_ids": made})
    left = rest("/rest/v1/gate_events", admin, {"select": "id", "id": f"in.({ids})"})
    record("TC-E2E-09", "Admin deletes the test gate records and their photos",
           f"{len(made)} deleted, none left", f"{dl.status_code}, deleted {dl.text.strip()}, left {len(left.json()) if left.status_code == 200 else '-'}",
           dl.status_code == 200 and left.status_code == 200 and len(left.json()) == 0)

    passed = sum(r["ok"] for r in results)
    print(f"\n{passed} of {len(results)} checks passed.")
    out = Path(__file__).resolve().parent.parent / "logs" / "e2e_results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"run_at": started.isoformat(), "results": results}, indent=2), encoding="utf-8")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
