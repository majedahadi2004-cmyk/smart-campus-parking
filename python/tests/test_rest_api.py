"""Tests for the /api routes with a fake database (no network).

They show the rules of the brief: valid data is saved (201), bad input is
rejected (400), no sign-in is 401, the wrong role is 403, and every error has
the same JSON shape.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import main
from app.api import user_db
from app.auth import get_db
from app.userdb import HTTPException

USERS = {  # token -> (user id, role, active)
    "admin-token": ("aaaaaaaa-0000-0000-0000-000000000001", "admin", True),
    "security-token": ("bbbbbbbb-0000-0000-0000-000000000002", "security", True),
    "staff-token": ("cccccccc-0000-0000-0000-000000000003", "staff", True),
    "inactive-token": ("dddddddd-0000-0000-0000-000000000004", "admin", False),
}
VEHICLE = "11111111-1111-1111-1111-111111111111"
PERMIT = "22222222-2222-2222-2222-222222222222"
REVIEW = "33333333-3333-3333-3333-333333333333"


class FakeAuthDB:
    async def user_id_for_token(self, token):
        return USERS.get(token, (None,))[0]

    async def profile(self, user_id):
        for uid, role, active in USERS.values():
            if uid == user_id:
                return {"role": role, "is_active": active}
        return None

    # used by the manual barrier open
    saved = []

    async def _get(self, path, params):
        return [{"display_name": "Test Officer"}] if path == "profiles" else []

    async def lots_by_name(self):
        return {"Lot A": {"id": "a", "capacity": 4, "occupied_count": 1}, "Lot B": {"id": "b", "capacity": 4, "occupied_count": 4}}

    async def vehicle_id_for_plate(self, plate):
        return VEHICLE if plate == "TST-1274" else None

    async def record_gate_check(self, plate, lot_id, confidence, decision):
        self.saved.append((plate, decision.decision, decision.reason))
        return "44444444-4444-4444-4444-444444444444"

    photos = {}

    async def save_violation_photo(self, violation_id, jpeg):
        self.photos[violation_id] = jpeg
        return f"violations/{violation_id}.jpg"


class FakeUserDB:
    """Stands in for PostgREST: keeps rows in memory."""

    def __init__(self):
        self.tables = {"visitor_passes": [], "vehicles": [{"id": VEHICLE, "plate_number": "TST-1274"}],
                       "vehicle_permits": [{"id": PERMIT, "status": "active"}], "profiles": [], "violations": []}
        self.decided = set()

    async def select(self, table, params):
        rows = self.tables[table]
        if "id" in params:
            rows = [r for r in rows if r["id"] == params["id"][3:]]
        if "plate_number" in params and params["plate_number"].startswith("eq."):
            rows = [r for r in rows if r["plate_number"] == params["plate_number"][3:]]
        return rows

    async def insert(self, table, row, select="*", messages=None):
        if table == "vehicles" and any(r["plate_number"] == row["plate_number"] for r in self.tables[table]):
            raise HTTPException(409, messages["23505"])
        row = {"id": f"new-{len(self.tables[table]) + 1}", **row}
        self.tables[table].append(row)
        return row

    async def update(self, table, match, changes, select="*"):
        key = "user_id" if table == "profiles" else "id"
        rows = [r for r in self.tables[table] if r.get(key) == match[key][3:]]
        for r in rows:
            r.update(changes)
        return rows

    async def rpc(self, function, args):
        if args["review_id"] in self.decided:
            return False
        self.decided.add(args["review_id"])
        return True


@pytest.fixture
def api():
    store = FakeUserDB()
    main.app.dependency_overrides[get_db] = lambda: FakeAuthDB()
    main.app.dependency_overrides[user_db] = lambda: store
    client = TestClient(main.app)
    client.store = store
    yield client
    main.app.dependency_overrides.clear()


def as_(role):
    return {"Authorization": f"Bearer {role}-token"}


def times(hours_from=0, hours_until=4):
    now = datetime.now(timezone.utc)
    return (now + timedelta(hours=hours_from)).isoformat(), (now + timedelta(hours=hours_until)).isoformat()


# ----- 201: valid data is saved -----

def test_create_pass_is_201_and_saved(api):
    start, end = times()
    response = api.post("/api/passes", json={"plate_number": " tst-9001 ", "valid_from": start, "valid_until": end}, headers=as_("staff"))
    assert response.status_code == 201
    body = response.json()
    assert body["plate_number"] == "TST-9001"
    assert body["host_id"] == USERS["staff-token"][0]
    assert response.headers["Location"] == f"/api/passes/{body['id']}"
    assert api.store.tables["visitor_passes"][0]["plate_number"] == "TST-9001"


def test_admin_adds_vehicle_and_permit(api):
    response = api.post("/api/vehicles", json={"plate_number": "abc 123"}, headers=as_("admin"))
    assert response.status_code == 201 and response.json()["plate_number"] == "ABC 123"
    response = api.post(f"/api/vehicles/{VEHICLE}/permits", json={"permit_type": "student", "valid_from": "2026-12-01", "valid_until": "2027-11-30"}, headers=as_("admin"))
    assert response.status_code == 201
    assert response.json()["status"] == "active"


def test_security_decides_review_once(api):
    first = api.post(f"/api/reviews/{REVIEW}/decision", json={"decision": "allow", "corrected_plate": "tst-1274"}, headers=as_("security"))
    assert first.status_code == 200 and first.json()["saved"] is True
    second = api.post(f"/api/reviews/{REVIEW}/decision", json={"decision": "deny"}, headers=as_("admin"))
    assert second.status_code == 409


# ----- 400: bad input is rejected, with the field named -----

@pytest.mark.parametrize("payload,field", [
    ({"plate_number": "", "valid_from": times()[0], "valid_until": times()[1]}, "plate_number"),
    ({"plate_number": "TST-9001!", "valid_from": times()[0], "valid_until": times()[1]}, "plate_number"),
    ({"plate_number": "TST-9001", "valid_from": times()[0]}, "valid_until"),
    ({"plate_number": "TST-9001", "valid_from": "tomorrow", "valid_until": times()[1]}, "valid_from"),
    ({"plate_number": "TST-9001", "valid_from": times()[0], "valid_until": times()[1], "host_id": "x"}, "host_id"),
])
def test_bad_pass_is_400(api, payload, field):
    response = api.post("/api/passes", json=payload, headers=as_("staff"))
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]
    assert api.store.tables["visitor_passes"] == []


def test_pass_ending_before_it_starts_is_400(api):
    start, end = times(4, 1)
    response = api.post("/api/passes", json={"plate_number": "TST-9001", "valid_from": start, "valid_until": end}, headers=as_("staff"))
    assert response.status_code == 400
    assert "after valid_from" in response.json()["detail"]


def test_permit_with_unknown_type_is_400(api):
    response = api.post(f"/api/vehicles/{VEHICLE}/permits", json={"permit_type": "vip", "valid_from": "2026-12-01", "valid_until": "2027-11-30"}, headers=as_("admin"))
    assert response.status_code == 400 and "permit_type" in response.json()["error"]["fields"]


def test_bad_id_in_path_is_400(api):
    response = api.patch("/api/permits/not-an-id", json={"status": "suspended"}, headers=as_("admin"))
    assert response.status_code == 400


# ----- 401: no valid sign-in -----

@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer expired"}, {"Authorization": "Basic abc"}])
def test_no_sign_in_is_401(api, headers):
    response = api.post("/api/vehicles", json={"plate_number": "TST-1"}, headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_signed_in"
    assert response.headers["WWW-Authenticate"] == "Bearer"


# ----- 403: signed in, but the role does not allow it -----

@pytest.mark.parametrize("method,path,payload,role", [
    ("post", "/api/vehicles", {"plate_number": "TST-1"}, "staff"),
    ("post", "/api/vehicles", {"plate_number": "TST-1"}, "security"),
    ("patch", f"/api/permits/{PERMIT}", {"status": "revoked"}, "security"),
    ("post", f"/api/reviews/{REVIEW}/decision", {"decision": "allow"}, "staff"),
    ("get", "/api/staff", None, "security"),
    ("post", "/api/staff", {"user_id": VEHICLE, "display_name": "X", "role": "admin"}, "staff"),
    ("get", "/api/passes", None, "inactive"),
])
def test_wrong_role_is_403(api, method, path, payload, role):
    kwargs = {"headers": as_(role)}
    if payload is not None:
        kwargs["json"] = payload
    response = getattr(api, method)(path, **kwargs)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert api.store.tables["vehicle_permits"][0]["status"] == "active"


def test_admin_cannot_change_own_access(api):
    me = USERS["admin-token"][0]
    response = api.patch(f"/api/staff/{me}", json={"is_active": False}, headers=as_("admin"))
    assert response.status_code == 403


# ----- business rules -----

def test_second_current_pass_is_409(api):
    start, end = times()
    api.post("/api/passes", json={"plate_number": "TST-9001", "valid_from": start, "valid_until": end}, headers=as_("staff"))
    response = api.post("/api/passes", json={"plate_number": "tst-9001", "valid_from": start, "valid_until": end}, headers=as_("security"))
    assert response.status_code == 409 and "Extend" in response.json()["detail"]


def test_duplicate_vehicle_is_409(api):
    response = api.post("/api/vehicles", json={"plate_number": "TST-1274"}, headers=as_("admin"))
    assert response.status_code == 409 and response.json()["detail"] == "TST-1274 is already registered."


def test_cancelled_permit_stays_cancelled(api):
    assert api.patch(f"/api/permits/{PERMIT}", json={"status": "revoked"}, headers=as_("admin")).status_code == 200
    assert api.patch(f"/api/permits/{PERMIT}", json={"status": "active"}, headers=as_("admin")).status_code == 409


def test_missing_pass_is_404(api):
    response = api.patch(f"/api/passes/{REVIEW}", json={"valid_until": times()[1]}, headers=as_("staff"))
    assert response.status_code == 404


# ----- error format and logging -----

def test_errors_have_one_shape_and_a_request_id(api):
    response = api.post("/api/vehicles", json={"plate_number": ""}, headers=as_("admin"))
    error = response.json()["error"]
    assert set(error) >= {"status", "code", "message", "request_id"}
    assert response.headers["X-Request-ID"] == error["request_id"]


def test_log_has_no_token_or_plate(api, caplog):
    caplog.set_level("INFO", logger="api")
    start, end = times()
    api.post("/api/passes", json={"plate_number": "SECRET-77", "valid_from": start, "valid_until": end}, headers=as_("staff"))
    text = caplog.text
    assert "POST /api/passes -> 201" in text
    assert "SECRET-77" not in text and "staff-token" not in text


# ----- Task 8 defect fixes (DEF-01, DEF-02) -----

def test_review_note_up_to_2000_characters(api):
    """FR-13: a note of up to 2,000 characters is accepted, longer is refused (was 500)."""
    ok = api.post(f"/api/reviews/{REVIEW}/decision", json={"decision": "deny", "note": "x" * 2000}, headers=as_("security"))
    assert ok.status_code == 200
    too_long = api.post(f"/api/reviews/{REVIEW}/decision", json={"decision": "deny", "note": "x" * 2001}, headers=as_("security"))
    assert too_long.status_code == 400 and "note" in too_long.json()["error"]["message"]


def test_review_queue_is_oldest_first(api):
    """FR-12: the queue is ordered by when the car was at the gate, oldest first (was by ID)."""
    seen = {}

    async def select(table, params):
        seen.update(table=table, **params)
        return []

    api.store.select = select
    assert api.get("/api/reviews", headers=as_("security")).status_code == 200
    assert seen["table"] == "security_reviews"
    assert seen["order"].startswith("gate_events(occurred_at).asc")
    assert seen["final_decision"] == "is.null"


def test_extend_pass_only_to_a_later_end(api):
    """FR-09: a pass can be extended only to an end later than its current end."""
    pass_id = "44444444-4444-4444-4444-444444444444"
    start, end = times()
    api.store.tables["visitor_passes"].append({"id": pass_id, "plate_number": "TST-9002", "valid_from": start, "valid_until": end})
    earlier = api.patch(f"/api/passes/{pass_id}", json={"valid_until": times(0, 1)[1]}, headers=as_("security"))
    assert earlier.status_code == 400 and "later" in earlier.json()["error"]["message"]
    later = api.patch(f"/api/passes/{pass_id}", json={"valid_until": times(0, 6)[1]}, headers=as_("security"))
    assert later.status_code == 200


def test_permit_ending_before_it_starts_is_400(api):
    """FR-06: a permit's end date must be on or after its start date."""
    response = api.post(f"/api/vehicles/{VEHICLE}/permits", json={"permit_type": "staff", "valid_from": "2027-01-10", "valid_until": "2027-01-09"}, headers=as_("admin"))
    assert response.status_code == 400


# ----- manual barrier open -----

def test_security_opens_barrier_by_hand(api):
    from app.gate import gate_signal

    FakeAuthDB.saved.clear()
    seq = gate_signal.seq
    response = api.post("/api/gate/manual-open", json={"reason": "Plate card damaged", "plate_number": "tst-1274"}, headers=as_("security"))
    assert response.status_code == 201
    assert response.json()["decision_reason"] == "Manual open by Test Officer: Plate card damaged"
    assert FakeAuthDB.saved == [("TST-1274", "allow", "Manual open by Test Officer: Plate card damaged")]
    assert gate_signal.seq == seq + 1 and gate_signal.decision == "allow"  # the model's gate opens


def test_manual_open_needs_a_reason_and_the_right_role(api):
    assert api.post("/api/gate/manual-open", json={"reason": ""}, headers=as_("security")).status_code == 400
    assert api.post("/api/gate/manual-open", json={"reason": "Visitor at gate"}, headers=as_("staff")).status_code == 403
    assert api.post("/api/gate/manual-open", json={"reason": "Visitor at gate"}).status_code == 401


# ----- violation reports -----

def test_security_reports_violation_in_own_name(api):
    response = api.post("/api/violations", json={"plate_number": " tst-1274 ", "violation_type": "wrong_lot", "note": "Parked in Lot A"}, headers=as_("security"))
    assert response.status_code == 201
    row = api.store.tables["violations"][0]
    assert row["plate_number"] == "TST-1274" and row["violation_type"] == "wrong_lot"
    assert row["reported_by"] == USERS["security-token"][0]
    assert row["vehicle_id"] == VEHICLE  # linked to the registered car


def test_violation_rules(api):
    assert api.post("/api/violations", json={"plate_number": "TST-1274", "violation_type": "speeding"}, headers=as_("security")).status_code == 400
    assert api.post("/api/violations", json={"plate_number": "!!", "violation_type": "other"}, headers=as_("security")).status_code == 400
    assert api.post("/api/violations", json={"plate_number": "TST-1274", "violation_type": "other"}, headers=as_("staff")).status_code == 403
    assert api.get("/api/violations", headers=as_("staff")).status_code == 403
    assert api.get("/api/violations", headers=as_("admin")).status_code == 200


def test_violation_photo_needs_existing_report(api):
    response = api.post("/api/violations/55555555-5555-5555-5555-555555555555/photo", content=b"x", headers=as_("security"))
    assert response.status_code == 404


# ----- forecast (public, counts only) -----

def test_forecast_is_public_and_within_capacity(api):
    response = api.get("/forecast?hours=6")
    assert response.status_code == 200
    body = response.json()
    assert [lot["lot"] for lot in body["lots"]] == ["Lot A", "Lot B"]
    for lot in body["lots"]:
        assert len(lot["hours"]) == 6
        assert all(0 <= h["predicted_occupied"] <= 4 and h["capacity"] == 4 for h in lot["hours"])
    assert body["lots"][1]["hours"][0]["predicted_occupied"] >= 3  # starts near the real count (4 of 4)


# ----- staff accounts and violation photos -----

def test_admin_adds_staff_and_changes_role_and_access(api):
    new = "66666666-6666-6666-6666-666666666666"
    response = api.post("/api/staff", json={"user_id": new, "display_name": " New Officer ", "role": "staff"}, headers=as_("admin"))
    assert response.status_code == 201
    assert response.json()["display_name"] == "New Officer" and response.json()["is_active"] is True
    response = api.patch(f"/api/staff/{new}", json={"role": "security", "is_active": False}, headers=as_("admin"))
    assert response.status_code == 200
    assert response.json()["role"] == "security" and response.json()["is_active"] is False


def test_violation_photo_is_shrunk_and_saved(api):
    import io

    from PIL import Image

    report = "77777777-7777-7777-7777-777777777777"
    api.store.tables["violations"].append({"id": report, "plate_number": "TST-1274"})
    FakeAuthDB.photos.clear()
    photo = io.BytesIO()
    Image.new("RGB", (2400, 1800), "gray").save(photo, "PNG")
    response = api.post(f"/api/violations/{report}/photo", content=photo.getvalue(), headers=as_("security"))
    assert response.status_code == 200 and response.json()["photo_path"] == f"violations/{report}.jpg"
    saved = Image.open(io.BytesIO(FakeAuthDB.photos[report]))
    assert saved.format == "JPEG" and max(saved.size) < 2400
    assert api.post(f"/api/violations/{report}/photo", content=b"not a photo", headers=as_("security")).status_code == 400
