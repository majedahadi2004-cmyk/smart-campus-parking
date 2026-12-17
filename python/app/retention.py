"""Photo retention rule.

A review photo is kept only while a security officer may still need it:
  - deleted once the review is decided (reviewed_at is set), and
  - never kept longer than PHOTO_RETENTION_DAYS (default 30), decided or not.
The gate event, its decision and the officer's note stay; only the photo goes.
The service runs the sweep at start-up and then every PHOTO_CLEANUP_MINUTES.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

log = logging.getLogger("gate_service")


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _reviewed_at(row: dict) -> datetime | None:
    reviews = row.get("security_reviews")
    if isinstance(reviews, dict):
        reviews = [reviews]
    times = [_parse(r.get("reviewed_at")) for r in reviews or []]
    times = [t for t in times if t]
    return max(times) if times else None


def photos_due(rows: list[dict], now: datetime, max_days: int) -> list[dict]:
    """The gate events whose photo must be deleted now."""
    oldest_allowed = now - timedelta(days=max_days)
    due = []
    for row in rows:
        if not row.get("photo_path"):
            continue
        taken = _parse(row.get("occurred_at"))
        if _reviewed_at(row) is not None or (taken is not None and taken < oldest_allowed):
            due.append(row)
    return due


async def sweep(db, max_days: int, now: datetime | None = None) -> int:
    """Deletes every photo that is due. Returns how many were deleted."""
    now = now or datetime.now(timezone.utc)
    rows = await db.events_with_photos()
    due = photos_due(rows, now, max_days)
    if due:
        await db.delete_photos([row["id"] for row in due], [row["photo_path"] for row in due])
    # Violation photos: kept max_days from the report, then deleted.
    old = []
    if hasattr(db, "old_violation_photos"):
        old = await db.old_violation_photos((now - timedelta(days=max_days)).isoformat())
        if old:
            await db.delete_violation_photos([row["id"] for row in old], [row["photo_path"] for row in old])
    return len(due) + len(old)


async def run_forever(db, max_days: int, every_minutes: int) -> None:
    while True:
        try:
            deleted = await sweep(db, max_days)
            if deleted:
                log.info("Photo retention: deleted %d photo(s).", deleted)
        except Exception as error:  # try again next round
            log.warning("Photo retention sweep failed: %s", error)
        await asyncio.sleep(every_minutes * 60)
