"""The lot controller's routes (/device/...) with a fake database and camera."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app import device, main
from app.auth import get_db
from types import SimpleNamespace

KEY = {"X-Device-Key": "test-device-key"}
EVENT = "22222222-2222-2222-2222-222222222222"


class FakeDB:
    def __init__(self):
        self.lots = {
            "Lot A": {"id": "lot-a", "name": "Lot A", "capacity": 4, "occupied_count": 1},
            "Lot B": {"id": "lot-b", "name": "Lot B", "capacity": 4, "occupied_count": 3},
        }
        self.events, self.reviews, self.checks = [], {}, []
        self.decisions, self.parked, self.removed = {}, {}, []

    async def lots_by_name(self):
        return self.lots

    async def set_occupancy(self, lot_id, occupied):
        for lot in self.lots.values():
            if lot["id"] == lot_id:
                lot["occupied_count"] = occupied

    async def add_sensor_events(self, lot_id, event_type, count):
        self.events += [(lot_id, event_type)] * count

    async def review_outcome(self, event_id):
        return self.reviews.get(event_id)

    async def gate_event_decision(self, event_id):
        return self.decisions.get(event_id)

    async def set_parked_lot(self, event_id, lot_id):
        self.parked[event_id] = lot_id

    async def remove_unclear_check(self, event_id):
        self.removed.append(event_id)
        return True

    async def known_plates(self):
        return []

    async def lot_exists(self, lot_id):
        return True

    async def lookups(self, plate, known_plates=None):
        from app.rules import Lookups

        return Lookups()

    async def record_gate_check(self, plate, lot_id, confidence, decision):
        self.checks.append((plate, lot_id, decision.decision))
        return EVENT


class FakeReader:
    detector = None

    def read(self, data):
        return SimpleNamespace(plate="ZZZ-9999", confidence=0.95, millis=5, found_by="test")


@pytest.fixture
def setup(monkeypatch):
    settings = main.settings
    monkeypatch.setattr(settings, "device_key", "test-device-key")
    monkeypatch.setattr(settings, "camera_url", "")
    monkeypatch.setattr(settings, "mock_camera", True)
    monkeypatch.setattr(settings, "save_review_photos", False)
    monkeypatch.setattr(settings, "gate_lot_name", "")

    async def fake_photo(request):
        return b"jpeg-bytes"

    monkeypatch.setattr(device, "take_photo", fake_photo)
    db = FakeDB()
    main.app.dependency_overrides[get_db] = lambda: db
    # No "with": the start-up (real plate reader, photo clean-up on the real database) must not run.
    old_reader = getattr(main.app.state, "reader", None)
    main.app.state.reader = FakeReader()
    yield TestClient(main.app), db, settings
    main.app.state.reader = old_reader
    main.app.dependency_overrides.clear()


def test_wrong_key_is_401(setup):
    client, _, _ = setup
    assert client.post("/device/lots", json={"lots": []}, headers={"X-Device-Key": "nope"}).status_code == 401
    assert client.post("/device/lots", json={"lots": []}).status_code == 401


def test_routes_off_without_a_key(setup, monkeypatch):
    client, _, settings = setup
    monkeypatch.setattr(settings, "device_key", "")
    assert client.post("/device/lots", json={"lots": []}, headers=KEY).status_code == 503


def test_lot_counts_update_occupancy_and_add_events(setup):
    client, db, _ = setup
    response = client.post("/device/lots", json={"lots": [{"name": "Lot A", "occupied": 3}, {"name": "Lot B", "occupied": 1}]}, headers=KEY)
    assert response.status_code == 200
    assert db.lots["Lot A"]["occupied_count"] == 3 and db.lots["Lot B"]["occupied_count"] == 1
    assert db.events.count(("lot-a", "entry")) == 2 and db.events.count(("lot-b", "exit")) == 2


def test_count_above_capacity_is_capped(setup):
    client, db, _ = setup
    client.post("/device/lots", json={"lots": [{"name": "Lot A", "occupied": 9}]}, headers=KEY)
    assert db.lots["Lot A"]["occupied_count"] == 4


def test_unknown_lot_is_400(setup):
    client, _, _ = setup
    assert client.post("/device/lots", json={"lots": [{"name": "Lot Z", "occupied": 1}]}, headers=KEY).status_code == 400


def test_gate_entry_returns_a_decision_without_the_plate(setup):
    client, db, _ = setup
    response = client.post("/device/gate/entry", headers=KEY)
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] in {"allow", "deny", "review", "inspect"}
    assert body["gate_event_id"] == EVENT and "plate_number" not in body
    assert db.checks and db.checks[0][0] == "ZZZ-9999"


def test_unknown_plate_is_not_allowed(setup):
    client, _, _ = setup
    assert client.post("/device/gate/entry", headers=KEY).json()["decision"] != "allow"


def test_review_status_pending_then_decided(setup):
    client, db, _ = setup
    assert client.get(f"/device/gate/{EVENT}", headers=KEY).json() == {"status": "gone"}  # no such check
    db.decisions[EVENT] = "review"
    assert client.get(f"/device/gate/{EVENT}", headers=KEY).json() == {"status": "pending"}
    db.reviews[EVENT] = "allow"
    assert client.get(f"/device/gate/{EVENT}", headers=KEY).json() == {"status": "allow"}


def test_review_status_bad_id_is_400(setup):
    client, _, _ = setup
    assert client.get("/device/gate/not-an-id", headers=KEY).status_code == 400


def test_gate_signal_follows_web_app_checks():
    from app.gate import CheckResult, GateSignal

    signal = GateSignal()
    assert signal.as_dict()["state"] == "idle"
    signal.checking()
    assert signal.as_dict()["seq"] == 1 and signal.as_dict()["state"] == "checking"
    signal.decided(CheckResult.model_construct(decision="allow", confidence=0.97, gate_event_id="abc"))
    data = signal.as_dict()
    assert (data["seq"], data["state"], data["decision"], data["gate_event_id"]) == (1, "decided", "allow", "abc")
    signal.checking()
    signal.failed()
    assert signal.as_dict()["seq"] == 2 and signal.as_dict()["state"] == "failed"


def test_parked_lot_saved_only_for_allowed_cars(setup):
    client, db, _ = setup
    allowed, denied, reviewed = (str(uuid.uuid4()) for _ in range(3))
    db.decisions = {allowed: "allow", denied: "deny", reviewed: "review"}
    db.reviews[reviewed] = "allow"

    assert client.post(f"/device/gate/{allowed}/parked", json={"lot": "Lot B"}, headers=KEY).status_code == 200
    assert db.parked[allowed] == "lot-b"
    assert client.post(f"/device/gate/{reviewed}/parked", json={"lot": "Lot A"}, headers=KEY).status_code == 200
    assert client.post(f"/device/gate/{denied}/parked", json={"lot": "Lot A"}, headers=KEY).status_code == 409
    assert client.post(f"/device/gate/{allowed}/parked", json={"lot": "Lot Z"}, headers=KEY).status_code == 400
    assert client.post(f"/device/gate/{uuid.uuid4()}/parked", json={"lot": "Lot A"}, headers=KEY).status_code == 404
    assert client.post("/device/gate/not-an-id/parked", json={"lot": "Lot A"}, headers=KEY).status_code == 400
    assert denied not in db.parked


def test_replaced_check_is_passed_to_the_database(setup, monkeypatch):
    client, db, _ = setup
    monkeypatch.setattr(device.gate_signal, "clear_read", True)
    event = str(uuid.uuid4())
    assert client.post(f"/device/gate/{event}/replaced", headers=KEY).json() == {"removed": True}
    assert db.removed == [event]
    assert client.post("/device/gate/nope/replaced", headers=KEY).status_code == 400
    assert client.post(f"/device/gate/{event}/replaced").status_code == 401


@pytest.mark.parametrize("confidence,decision,kept", [(0.95, "deny", 0), (0.40, "review", 1)])
def test_photo_is_kept_only_for_a_review(setup, monkeypatch, confidence, decision, kept):
    client, _, settings = setup
    saved = []

    async def keep(db, event_id, data):
        saved.append((event_id, data))

    monkeypatch.setattr(settings, "save_review_photos", True)
    monkeypatch.setattr(device, "keep_review_photo", keep)
    monkeypatch.setattr(FakeReader, "read", lambda self, data: SimpleNamespace(plate="ZZZ-9999", confidence=confidence, millis=5, found_by="test"))
    assert client.post("/device/gate/entry", headers=KEY).json()["decision"] == decision
    assert len(saved) == kept


def test_no_photo_is_kept_for_an_allowed_car(setup, monkeypatch):
    from datetime import date, timedelta

    from app.rules import Lookups, Permit, Vehicle

    client, db, settings = setup
    saved, today = [], date.today()

    async def keep(db, event_id, data):
        saved.append(event_id)

    async def lookups(plate, known_plates=None):
        return Lookups(vehicle=Vehicle("v1", plate, (Permit("p1", "staff", "active", today - timedelta(days=1), today + timedelta(days=1)),)))

    monkeypatch.setattr(settings, "save_review_photos", True)
    monkeypatch.setattr(settings, "spot_check_rate", 0.0)
    monkeypatch.setattr(device, "keep_review_photo", keep)
    db.lookups = lookups
    assert client.post("/device/gate/entry", headers=KEY).json()["decision"] == "allow"
    assert saved == []


@pytest.mark.parametrize("decision,final,removed", [
    ("review", None, True),       # unclear or misread plate, still open: the retake replaces it
    ("review", "allow", False),   # an officer already decided it
    ("inspect", None, False),     # expired or suspended permit: always left for security
])
def test_retake_removes_only_an_open_unclear_check(decision, final, removed):
    import asyncio

    import httpx

    from app.db import Database

    deleted = []

    def rest(request):
        if request.method == "DELETE":
            deleted.append(request.url.path.rsplit("/", 1)[-1])
            return httpx.Response(204)
        return httpx.Response(200, json=[{"decision": decision, "photo_path": None, "security_reviews": {"final_decision": final}}])

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(rest)) as client:
            return await Database(SimpleNamespace(supabase_url="http://test", supabase_service_key="test"), client).remove_unclear_check(EVENT)

    assert asyncio.run(run()) is removed
    assert deleted == (["security_reviews", "gate_events"] if removed else [])


@pytest.mark.parametrize("decision,confidence,removed", [
    ("allow", 0.97, True),
    ("deny", 0.90, True),
    ("inspect", 0.95, True),    # clear read of an expired permit: its own case takes over
    ("review", 0.40, False),    # the second photo was unclear too
    ("allow", None, False),     # manual open: no plate was read
])
def test_first_check_goes_only_after_a_clear_retake(setup, monkeypatch, decision, confidence, removed):
    from app.gate import CheckResult, GateSignal

    client, db, _ = setup
    signal = GateSignal()
    monkeypatch.setattr(device, "gate_signal", signal)
    signal.checking()
    signal.decided(CheckResult(decision=decision, plate_number="TST-1234", confidence=confidence, decision_reason="test", gate_event_id=str(uuid.uuid4())))
    event = str(uuid.uuid4())
    assert client.post(f"/device/gate/{event}/replaced", headers=KEY).json() == {"removed": removed}
    assert db.removed == ([event] if removed else [])
