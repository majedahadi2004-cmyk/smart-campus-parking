"""Photo retention rule: delete once decided, and after 30 days at most."""

import asyncio
from datetime import datetime, timedelta, timezone

from app.retention import photos_due, sweep

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def row(event_id, days_old, reviewed=None, photo=True):
    return {
        "id": event_id,
        "photo_path": f"{event_id}.jpg" if photo else None,
        "occurred_at": (NOW - timedelta(days=days_old)).isoformat(),
        "security_reviews": [{"reviewed_at": reviewed}],
    }


def ids(rows):
    return [r["id"] for r in rows]


def test_open_recent_review_keeps_its_photo():
    assert photos_due([row("a", 2)], NOW, 30) == []


def test_decided_review_photo_is_deleted_even_if_recent():
    assert ids(photos_due([row("a", 0, reviewed=NOW.isoformat())], NOW, 30)) == ["a"]


def test_open_review_older_than_limit_is_deleted():
    assert ids(photos_due([row("a", 31)], NOW, 30)) == ["a"]


def test_exactly_at_limit_is_kept():
    assert photos_due([row("a", 30)], NOW, 30) == []


def test_rows_without_a_photo_are_ignored():
    assert photos_due([row("a", 90, photo=False)], NOW, 30) == []


def test_review_given_as_single_object_and_z_times():
    r = row("a", 1)
    r["security_reviews"] = {"reviewed_at": "2026-12-01T10:00:00Z"}
    assert ids(photos_due([r], NOW, 30)) == ["a"]


class FakeDB:
    def __init__(self, rows):
        self.rows, self.deleted = rows, None

    async def events_with_photos(self):
        return self.rows

    async def delete_photos(self, event_ids, paths):
        self.deleted = (event_ids, paths)


def test_sweep_deletes_only_due_photos():
    db = FakeDB([row("keep", 1), row("old", 40), row("done", 0, reviewed=NOW.isoformat())])
    assert asyncio.run(sweep(db, 30, now=NOW)) == 2
    assert db.deleted == (["old", "done"], ["old.jpg", "done.jpg"])


def test_sweep_with_nothing_due_makes_no_delete_call():
    db = FakeDB([row("keep", 1)])
    assert asyncio.run(sweep(db, 30, now=NOW)) == 0
    assert db.deleted is None


def test_old_violation_photo_is_deleted_after_the_limit():
    class ViolationDB(FakeDB):
        async def old_violation_photos(self, before_iso):
            self.before = before_iso
            return [{"id": "v1", "photo_path": "violations/v1.jpg"}]

        async def delete_violation_photos(self, ids, paths):
            self.violations_deleted = (ids, paths)

    db = ViolationDB([])
    assert asyncio.run(sweep(db, 30, now=NOW)) == 1
    assert db.before == (NOW - timedelta(days=30)).isoformat()
    assert db.violations_deleted == (["v1"], ["violations/v1.jpg"])
