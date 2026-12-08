r"""Runs the Task 7 checks against the running service and the real database.

    .venv\Scripts\python -m uvicorn app.main:app --port 8000      (first window)
    .venv\Scripts\python tools\api_demo.py                        (second window)

Signs in as the three synthetic test accounts (tools/seed_test_accounts.py),
then shows: valid data is saved (201 and read back), bad input is 400, no
sign-in is 401, the wrong role is 403, and business rules give 404/409.
Plates are random test plates (TST-A....), so it can be run again.
Tokens and passwords are never printed. Results also go to
logs/api_demo_results.json for the API document.
"""

from __future__ import annotations

import json
import random
import string
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.settings import ENV_FILE, get_settings  # noqa: E402

API = "http://localhost:8000"


def env_value(name: str) -> str:
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip()
    sys.exit(f"{name} is missing in python/.env. Run tools/seed_test_accounts.py first.")


def sign_in(role: str) -> tuple[str, str]:
    s = get_settings()
    r = httpx.post(
        f"{s.supabase_url.rstrip('/')}/auth/v1/token",
        params={"grant_type": "password"},
        headers={"apikey": s.supabase_publishable_key},
        json={"email": env_value(f"TEST_{role.upper()}_EMAIL"), "password": env_value(f"TEST_{role.upper()}_PASSWORD")},
        timeout=20,
    )
    if r.status_code != 200:
        sys.exit(f"Sign-in failed for the {role} test account (HTTP {r.status_code}).")
    body = r.json()
    return body["access_token"], body["user"]["id"]


results = []


def check(step, who, method, path, expected, token=None, payload=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    r = httpx.request(method, f"{API}{path}", headers=headers, json=payload, timeout=30)
    ok = r.status_code == expected
    try:
        body = r.json()
    except ValueError:
        body = None
    if path == "/api/staff" and isinstance(body, list):
        body = {"note": f"{len(body)} staff profiles (names left out of this file)"}
    results.append({"step": step, "who": who, "request": f"{method} {path}", "body": payload,
                    "expected": expected, "got": r.status_code, "ok": ok, "response": body})
    mark = "PASS" if ok else "FAIL"
    print(f"{mark}  {expected} vs {r.status_code}  {who:<9} {method:<5} {path:<52} {step}")
    return body


def main() -> None:
    tokens = {role: sign_in(role) for role in ("admin", "security", "staff")}
    admin, admin_id = tokens["admin"]
    security, _ = tokens["security"]
    staff, _ = tokens["staff"]
    tag = "".join(random.choices(string.digits, k=4))
    pass_plate, car_plate = f"TST-P{tag}", f"TST-A{tag}"
    now = datetime.now(timezone.utc)
    start, end = now.isoformat(), (now + timedelta(hours=2)).isoformat()

    print(f"Service {API} · test plates {pass_plate}, {car_plate}\n")
    check("Service is up", "anyone", "GET", "/health", 200)
    check("Who am I", "staff", "GET", "/api/me", 200, staff)

    created = check("Create visitor pass", "staff", "POST", "/api/passes", 201, staff,
                    {"plate_number": pass_plate.lower(), "valid_from": start, "valid_until": end})
    pass_id = (created or {}).get("id", str(uuid.uuid4()))
    listed = check("Read it back (saved)", "staff", "GET", "/api/passes?active=true", 200, staff)
    found = any(p.get("id") == pass_id for p in (listed if isinstance(listed, list) else []))
    results[-1]["ok"] = results[-1]["ok"] and found
    print(f"      saved pass found in the list: {found}")
    check("Empty plate", "staff", "POST", "/api/passes", 400, staff, {"plate_number": "", "valid_from": start, "valid_until": end})
    check("Ends before it starts", "staff", "POST", "/api/passes", 400, staff, {"plate_number": pass_plate, "valid_from": end, "valid_until": start})
    check("No sign-in", "nobody", "POST", "/api/passes", 401, None, {"plate_number": pass_plate, "valid_from": start, "valid_until": end})
    check("Invalid token", "nobody", "GET", "/api/me", 401, "not-a-real-token")
    check("Second pass for same plate", "security", "POST", "/api/passes", 409, security, {"plate_number": pass_plate, "valid_from": start, "valid_until": end})
    check("Extend the pass", "security", "PATCH", f"/api/passes/{pass_id}", 200, security, {"valid_until": (now + timedelta(hours=3)).isoformat()})

    check("Staff adds a vehicle", "staff", "POST", "/api/vehicles", 403, staff, {"plate_number": car_plate})
    vehicle = check("Admin adds a vehicle", "admin", "POST", "/api/vehicles", 201, admin, {"plate_number": car_plate})
    vehicle_id = (vehicle or {}).get("id", str(uuid.uuid4()))
    check("Same plate again", "admin", "POST", "/api/vehicles", 409, admin, {"plate_number": car_plate})
    permit = check("Admin adds a permit", "admin", "POST", f"/api/vehicles/{vehicle_id}/permits", 201, admin,
                   {"permit_type": "student", "valid_from": date.today().isoformat(), "valid_until": (date.today() + timedelta(days=365)).isoformat()})
    permit_id = (permit or {}).get("id", str(uuid.uuid4()))
    check("Unknown permit type", "admin", "POST", f"/api/vehicles/{vehicle_id}/permits", 400, admin,
          {"permit_type": "vip", "valid_from": "2026-12-01", "valid_until": "2027-11-30"})
    check("Security cancels a permit", "security", "PATCH", f"/api/permits/{permit_id}", 403, security, {"status": "revoked"})
    check("Admin cancels the permit", "admin", "PATCH", f"/api/permits/{permit_id}", 200, admin, {"status": "revoked"})
    check("Reactivate cancelled permit", "admin", "PATCH", f"/api/permits/{permit_id}", 409, admin, {"status": "active"})

    check("Staff decides a review", "staff", "POST", f"/api/reviews/{uuid.uuid4()}/decision", 403, staff, {"decision": "allow"})
    check("Review that does not exist", "security", "POST", f"/api/reviews/{uuid.uuid4()}/decision", 404, security, {"decision": "deny"})
    check("Security lists staff", "security", "GET", "/api/staff", 403, security)
    check("Admin lists staff", "admin", "GET", "/api/staff", 200, admin)
    check("Admin removes own access", "admin", "PATCH", f"/api/staff/{admin_id}", 403, admin, {"is_active": False})

    passed = sum(r["ok"] for r in results)
    print(f"\n{passed} of {len(results)} checks passed.")
    out = Path(__file__).resolve().parent.parent / "logs" / "api_demo_results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"run_at": now.isoformat(), "results": results}, indent=2), encoding="utf-8")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
