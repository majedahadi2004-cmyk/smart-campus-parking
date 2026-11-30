"""One test per row of the rules table in PYTHON_PROMPT.md, plus edge cases."""

import random
from datetime import date, datetime, timedelta, timezone

from app.rules import (
    ALLOW, DENY, INSPECT, REVIEW,
    Lookups, Permit, Vehicle, VisitorPass,
    best_permit, decide, edit_distance_is_one, near_match, normalize_plate,
)

TODAY = date(2026, 11, 16)
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)


def permit(pid="p1", status="active", start=-60, end=300, kind="student"):
    return Permit(pid, kind, status, TODAY + timedelta(days=start), TODAY + timedelta(days=end))


def vehicle(*permits, plate="TST-1274"):
    return Vehicle("v1", plate, tuple(permits))


def run(plate="TST-1274", conf=0.95, **lookups):
    return decide(plate, conf, Lookups(**lookups), today=TODAY, threshold=0.70)


# ---- Row 1: unclear read ----

def test_no_plate_is_review():
    result = run(plate="", conf=0.0)
    assert (result.decision, result.reason) == (REVIEW, "Plate read was unclear")


def test_low_confidence_is_review_even_with_a_permit():
    result = run(conf=0.55, vehicle=vehicle(permit()))
    assert result.decision == REVIEW
    assert result.vehicle_id is None and result.permit_id is None


def test_confidence_exactly_at_threshold_is_accepted():
    assert run(conf=0.70, vehicle=vehicle(permit())).decision == ALLOW


# ---- Row 2: visitor pass ----

def test_valid_visitor_pass_allows():
    vp = VisitorPass("vp1", "TST-9001", NOW - timedelta(hours=1), NOW + timedelta(hours=3))
    result = run(plate="TST-9001", valid_pass=vp)
    assert (result.decision, result.reason, result.visitor_pass_id) == (ALLOW, "Plate matches a valid visitor pass", "vp1")


# ---- Row 3: active permit ----

def test_active_in_date_permit_allows_with_links():
    result = run(vehicle=vehicle(permit()))
    assert (result.decision, result.reason) == (ALLOW, "Plate matches an active permit")
    assert (result.vehicle_id, result.permit_id) == ("v1", "p1")


# ---- Row 4: revoked ----

def test_revoked_permit_denies_without_links():
    result = run(vehicle=vehicle(permit(status="revoked")))
    assert (result.decision, result.reason) == (DENY, "Permit has been revoked")
    assert result.vehicle_id is None and result.permit_id is None


# ---- Row 5: suspended ----

def test_suspended_permit_inspects_with_links():
    result = run(vehicle=vehicle(permit(status="suspended")))
    assert (result.decision, result.reason) == (INSPECT, "Permit is suspended - security check required")
    assert result.permit_id == "p1"


# ---- Row 6: expired ----

def test_expired_permit_inspects():
    result = run(vehicle=vehicle(permit(start=-400, end=-35)))
    assert (result.decision, result.reason) == (INSPECT, "Permit has expired - security check required")
    assert result.vehicle_id == "v1"


def test_permit_ending_today_still_allows():
    assert run(vehicle=vehicle(permit(end=0))).decision == ALLOW


# ---- Row 7: near match ----

def test_one_character_off_is_review_with_the_possible_plate():
    result = run(plate="TST-1275", known_plates=["TST-1274", "TST-2096"])
    assert result.decision == REVIEW
    assert result.reason == "No clear match - possible plate TST-1274"


def test_two_possible_plates_is_not_a_clear_hint():
    assert run(plate="TST-1270", known_plates=["TST-1274", "TST-1275"]).decision == DENY


# ---- Row 8: nothing ----

def test_unknown_plate_denies():
    result = run(plate="TST-5555", known_plates=["TST-1274"])
    assert (result.decision, result.reason) == (DENY, "No permit or visitor pass found")
    assert result.vehicle_id is None


def test_registered_vehicle_without_permit_denies():
    assert run(vehicle=vehicle()).decision == DENY


# ---- Order of the rules ----

def test_visitor_pass_wins_over_a_revoked_permit():
    vp = VisitorPass("vp1", "TST-1274", NOW, NOW + timedelta(hours=2))
    assert run(vehicle=vehicle(permit(status="revoked")), valid_pass=vp).decision == ALLOW


# ---- Several permits ----

def test_active_permit_wins_over_newer_suspended_one():
    old_active = permit("old", start=-200, end=100)
    new_suspended = permit("new", status="suspended", start=-10, end=300)
    result = run(vehicle=vehicle(old_active, new_suspended))
    assert (result.decision, result.permit_id) == (ALLOW, "old")


def test_most_recent_permit_used_when_none_is_valid():
    older_revoked = permit("old", status="revoked", start=-500, end=-200)
    newer_suspended = permit("new", status="suspended", start=-30, end=300)
    assert best_permit((older_revoked, newer_suspended), TODAY).id == "new"
    assert run(vehicle=vehicle(older_revoked, newer_suspended)).decision == INSPECT


def test_permit_not_started_yet_denies():
    assert run(vehicle=vehicle(permit(start=5, end=300))).decision == DENY


# ---- Spot check ----

def test_spot_check_off_by_default():
    results = {run(vehicle=vehicle(permit())).decision for _ in range(50)}
    assert results == {ALLOW}


def test_spot_check_turns_some_allows_into_inspect_with_links():
    rng = random.Random(1)
    results = [
        decide("TST-1274", 0.95, Lookups(vehicle=vehicle(permit())), today=TODAY, spot_check_rate=0.5, rng=rng)
        for _ in range(200)
    ]
    spots = [r for r in results if r.decision == INSPECT]
    assert 60 < len(spots) < 140
    assert all(r.reason == "Random security spot check" and r.permit_id == "p1" for r in spots)


def test_spot_check_never_applies_to_visitors():
    vp = VisitorPass("vp1", "TST-9001", NOW, NOW + timedelta(hours=2))
    result = decide("TST-9001", 0.95, Lookups(valid_pass=vp), today=TODAY, spot_check_rate=1.0)
    assert result.decision == ALLOW


# ---- Helpers ----

def test_normalize_plate():
    assert normalize_plate("  tst-1274 ") == "TST-1274"
    assert normalize_plate("ab   12\t3") == "AB 12 3"
    assert normalize_plate(None) == ""


def test_edit_distance():
    assert edit_distance_is_one("TST-1274", "TST-1275")
    assert edit_distance_is_one("TST-127", "TST-1274")
    assert not edit_distance_is_one("TST-1274", "TST-1274")
    assert not edit_distance_is_one("TST-1274", "TST-1288")
    assert near_match("tst-1275", ["TST-1274"]) == "TST-1274"


def test_resolve_plate_ignores_spaces_and_dashes():
    from app.rules import resolve_plate
    known = ["TST-1274", "TST-2233"]
    assert resolve_plate("TST 1274", known) == "TST-1274"
    assert resolve_plate("tst1274", known) == "TST-1274"
    assert resolve_plate("TST-1274", known) == "TST-1274"
    assert resolve_plate("TST 9999", known) == "TST 9999"
    assert resolve_plate("", known) == ""
    # Two stored plates with the same characters: no guess.
    assert resolve_plate("AB12", ["AB-12", "AB 12"]) == "AB12"
    # Look-alike characters, only when one stored plate fits.
    assert resolve_plate("TST-500O", ["TST-5000", "TST-1274"]) == "TST-5000"
    assert resolve_plate("TST-I274", ["TST-1274"]) == "TST-1274"
    assert resolve_plate("TST-500O", ["TST-5000", "TST-50O0"]) == "TST-500O"


def test_real_reasons_never_end_with_sample():
    for result in (run(vehicle=vehicle(permit())), run(plate=""), run(plate="X-1", known_plates=[])):
        assert not result.reason.endswith("[sample]")
