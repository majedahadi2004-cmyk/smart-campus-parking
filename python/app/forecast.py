"""Hourly occupancy forecast per lot (project brief: forecast each lot's occupancy
for the coming hours from history and the class timetable).

Pure module: no database, no network. It reads forecast/history.csv (SYNTHETIC
history from tools/make_history.py, the brief's fallback while there is too little
real sensor data) and forecast/timetable.csv (a synthetic class timetable).

Model: ridge regression (numpy; scikit-learn is not installed in the service's
environment) on the lot, day of week, hour of day and the number of students
scheduled for that hour and the next. It predicts the share of the lot that is
taken, so the same model serves the 50-space lots and the 4-bay model lots.

Hook for real data: predict(..., observed=n) takes the lot's occupied count right
now (e.g. parking_lots.occupied_count or recent sensor_events) and pulls the first
hours toward it; the pull halves every hour.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "forecast"
TIMETABLE_FILE = DATA / "timetable.csv"
HISTORY_FILE = DATA / "history.csv"
HISTORY_CAPACITY = 50  # spaces per lot in the history
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
LOTS = ["Lot A", "Lot B"]
RIDGE = 1.0


# ----- timetable -----

@dataclass(frozen=True)
class Block:
    day: int  # 0 = Monday
    start: time
    end: time
    students: int


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def load_timetable(path: Path = TIMETABLE_FILE) -> tuple[Block, ...]:
    return tuple(
        Block(DAYS.index(r["day"]), time.fromisoformat(r["start"]), time.fromisoformat(r["end"]), int(r["students"]))
        for r in _rows(path)
    )


def students_at(table: tuple[Block, ...], at: datetime) -> int:
    """Students scheduled in class at any moment of the hour starting at `at`."""
    start = at.replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=1)
    total = 0
    for b in table:
        if b.day != start.weekday():
            continue
        b_start = datetime.combine(start.date(), b.start)
        b_end = datetime.combine(start.date(), b.end)
        if b_start < end and b_end > start:
            total += b.students
    return total


# ----- history -----

@dataclass(frozen=True)
class Point:
    hour: datetime
    lot: str
    occupied: int


def load_history(path: Path = HISTORY_FILE) -> list[Point]:
    return [Point(datetime.fromisoformat(r["hour"]), r["lot"], int(r["occupied"])) for r in _rows(path)]


# ----- model -----

def features(lot: str, at: datetime, table: tuple[Block, ...]) -> np.ndarray:
    lot_b = 1.0 if lot == LOTS[1] else 0.0
    now = students_at(table, at) / 100
    nxt = students_at(table, at + timedelta(hours=1)) / 100
    dow = np.zeros(7)
    dow[at.weekday()] = 1
    hour = np.zeros(24)
    hour[at.hour] = 1
    return np.concatenate((
        [1.0, lot_b, now, nxt, lot_b * now, lot_b * nxt],
        dow, hour, lot_b * dow, lot_b * hour,
    ))


@dataclass(frozen=True)
class Model:
    weights: np.ndarray
    table: tuple[Block, ...]

    def share(self, lot: str, at: datetime) -> float:
        """Predicted share of the lot taken (0..1)."""
        return float(np.clip(features(lot, at, self.table) @ self.weights, 0.0, 1.0))


def train(points: list[Point], table: tuple[Block, ...]) -> Model:
    x = np.array([features(p.lot, p.hour, table) for p in points])
    y = np.array([p.occupied / HISTORY_CAPACITY for p in points])
    reg = RIDGE * np.eye(x.shape[1])
    reg[0, 0] = 0.0  # no penalty on the intercept
    weights = np.linalg.solve(x.T @ x + reg, x.T @ y)
    return Model(weights, table)


@lru_cache(maxsize=1)
def default_model() -> Model:
    return train(load_history(), load_timetable())


def predict(lot: str, from_datetime: datetime, hours: int = 12, capacity: int = HISTORY_CAPACITY,
            observed: int | None = None, model: Model | None = None) -> list[dict]:
    """Forecast for the next `hours` hours, starting with the hour of from_datetime.
    capacity scales the prediction to the lot (50, or 4 on the physical model).
    observed (optional) is the lot's count right now, used to correct the first hours."""
    if lot not in LOTS:
        raise ValueError(f"Unknown lot: {lot}")
    model = model or default_model()
    start = from_datetime.replace(minute=0, second=0, microsecond=0)
    offset = 0.0
    if observed is not None and capacity > 0:
        offset = observed / capacity - model.share(lot, start)
    out = []
    for h in range(max(hours, 0)):
        at = start + timedelta(hours=h)
        share = min(max(model.share(lot, at) + offset * 0.5 ** h, 0.0), 1.0)
        out.append({"hour": at.isoformat(timespec="minutes"), "predicted_occupied": int(round(share * capacity)), "capacity": capacity})
    return out


# ----- evaluation -----

def evaluate(points: list[Point] | None = None, table: tuple[Block, ...] | None = None, held_out_days: int = 14) -> dict:
    """Trains on all but the last `held_out_days` days and compares the mean absolute
    error (in spaces of a 50-space lot) of the model and of the baseline
    "same hour last week" on the held-out days."""
    points = points if points is not None else load_history()
    table = table if table is not None else load_timetable()
    cutoff = max(p.hour for p in points).replace(hour=0, minute=0) - timedelta(days=held_out_days - 1)
    train_pts = [p for p in points if p.hour < cutoff]
    test_pts = [p for p in points if p.hour >= cutoff]
    model = train(train_pts, table)
    by_key = {(p.lot, p.hour): p.occupied for p in points}
    model_err, base_err = [], []
    per_lot: dict[str, dict[str, list[float]]] = {lot: {"model": [], "baseline": []} for lot in LOTS}
    for p in test_pts:
        last_week = by_key.get((p.lot, p.hour - timedelta(days=7)))
        if last_week is None:
            continue
        m = abs(model.share(p.lot, p.hour) * HISTORY_CAPACITY - p.occupied)
        b = abs(last_week - p.occupied)
        model_err.append(m)
        base_err.append(b)
        per_lot[p.lot]["model"].append(m)
        per_lot[p.lot]["baseline"].append(b)
    return {
        "train_hours": len(train_pts),
        "test_hours": len(model_err),
        "held_out_from": cutoff.date().isoformat(),
        "model_mae": round(float(np.mean(model_err)), 2),
        "baseline_mae": round(float(np.mean(base_err)), 2),
        "per_lot": {lot: {k: round(float(np.mean(v)), 2) for k, v in d.items()} for lot, d in per_lot.items()},
    }
