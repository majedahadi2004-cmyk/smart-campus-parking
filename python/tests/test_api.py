"""API tests with a fake database: sign-in checks and the /check-plate flow."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import main
from app.auth import get_db
from app.rules import Lookups, Permit, Vehicle


class FakeDB:
    def __init__(self, role="admin", active=True):
        self.role, self.active = role, active
        self.saved = []

    async def user_id_for_token(self, token):
        return "user-1" if token == "good" else None

    async def profile(self, user_id):
        return {"role": self.role, "is_active": self.active}

    async def known_plates(self):
        return ["TST-1274"]

    async def lot_exists(self, lot_id):
        return lot_id == "11111111-1111-1111-1111-111111111111"

    async def lookups(self, plate, known_plates=None):
        if plate == "TST-1274":
            today = date.today()
            return Lookups(vehicle=Vehicle("v1", plate, (Permit("p1", "staff", "active", today - timedelta(days=1), today + timedelta(days=30)),)))
        return Lookups(known_plates=["TST-1274"])

    async def record_gate_check(self, plate, lot_id, confidence, decision):
        self.saved.append((plate, lot_id, confidence, decision))
        return "event-1"


@pytest.fixture
def client_with():
    def make(db):
        main.app.dependency_overrides[get_db] = lambda: db
        return TestClient(main.app)
    yield make
    main.app.dependency_overrides.clear()


def test_health_needs_no_sign_in():
    assert TestClient(main.app).get("/health").json()["status"] == "ok"


def test_missing_token_is_401(client_with):
    response = client_with(FakeDB()).post("/check-plate", json={"plate_number": "TST-1274", "confidence": 0.9})
    assert response.status_code == 401


def test_bad_token_is_401(client_with):
    response = client_with(FakeDB()).post("/check-plate", json={"plate_number": "TST-1274", "confidence": 0.9}, headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401


@pytest.mark.parametrize("role,active", [("security", True), ("staff", True), ("admin", False)])
def test_non_admin_is_403(client_with, role, active):
    response = client_with(FakeDB(role, active)).post("/check-plate", json={"plate_number": "TST-1274", "confidence": 0.9}, headers={"Authorization": "Bearer good"})
    assert response.status_code == 403


def test_allow_is_saved_and_returned(client_with):
    db = FakeDB()
    response = client_with(db).post(
        "/check-plate",
        json={"plate_number": " tst-1274 ", "confidence": 0.95, "lot_id": "11111111-1111-1111-1111-111111111111"},
        headers={"Authorization": "Bearer good"},
    )
    body = response.json()
    assert response.status_code == 200
    assert {k: body[k] for k in ("decision", "plate_number", "confidence", "decision_reason", "gate_event_id")} == {
        "decision": "allow", "plate_number": "TST-1274", "confidence": 0.95, "decision_reason": "Plate matches an active permit", "gate_event_id": "event-1",
    }
    assert db.saved[0][3].permit_id == "p1"


def test_unknown_lot_is_400(client_with):
    response = client_with(FakeDB()).post(
        "/check-plate",
        json={"plate_number": "TST-1274", "confidence": 0.95, "lot_id": "22222222-2222-2222-2222-222222222222"},
        headers={"Authorization": "Bearer good"},
    )
    assert response.status_code == 400


def test_bad_lot_id_is_400_with_field(client_with):
    response = client_with(FakeDB()).post("/check-plate", json={"plate_number": "X", "confidence": 0.9, "lot_id": "abc"}, headers={"Authorization": "Bearer good"})
    assert response.status_code == 400
    assert "lot_id" in response.json()["error"]["fields"]


def test_cors_allows_the_web_app():
    response = TestClient(main.app).options(
        "/check-plate",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"},
    )
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
