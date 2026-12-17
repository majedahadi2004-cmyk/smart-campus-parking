"""Occupancy forecast (app/forecast.py) on the synthetic history."""

from datetime import datetime

import pytest

from app.forecast import LOTS, default_model, evaluate, load_timetable, predict, students_at

MONDAY_9 = datetime(2026, 12, 21, 9, 0)


def test_timetable_counts_students_in_class():
    table = load_timetable()
    assert students_at(table, MONDAY_9) > 0
    assert students_at(table, datetime(2026, 12, 20, 9, 0)) == 0  # Sunday


@pytest.mark.parametrize("lot", LOTS)
def test_predictions_stay_within_capacity(lot):
    for capacity in (50, 4):
        rows = predict(lot, datetime(2026, 12, 21, 0, 30), hours=24, capacity=capacity)
        assert len(rows) == 24
        assert all(0 <= r["predicted_occupied"] <= capacity and r["capacity"] == capacity for r in rows)


def test_forecast_starts_at_the_hour_and_steps_hourly():
    rows = predict("Lot A", datetime(2026, 12, 21, 7, 45), hours=3)
    assert [r["hour"] for r in rows] == ["2026-12-21T07:00", "2026-12-21T08:00", "2026-12-21T09:00"]


def test_class_hours_busier_than_night():
    day = predict("Lot B", MONDAY_9, hours=1)[0]["predicted_occupied"]
    night = predict("Lot B", datetime(2026, 12, 21, 3), hours=1)[0]["predicted_occupied"]
    assert day > night + 10


def test_observed_count_pulls_first_hours():
    base = predict("Lot B", datetime(2026, 12, 21, 3), hours=4, capacity=4)
    pulled = predict("Lot B", datetime(2026, 12, 21, 3), hours=4, capacity=4, observed=4)
    assert pulled[0]["predicted_occupied"] == 4
    assert pulled[0]["predicted_occupied"] > base[0]["predicted_occupied"]


def test_unknown_lot_is_rejected():
    with pytest.raises(ValueError):
        predict("Lot Z", MONDAY_9)


def test_deterministic():
    assert predict("Lot A", MONDAY_9) == predict("Lot A", MONDAY_9)
    assert default_model() is default_model()


def test_evaluate_beats_same_hour_last_week():
    result = evaluate()
    assert result["test_hours"] == 14 * 24 * 2
    assert result["model_mae"] >= 0 and result["baseline_mae"] >= 0
    assert result["model_mae"] < result["baseline_mae"]
    assert evaluate() == result
