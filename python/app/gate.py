"""The gate check shared by the web app's Gate tab (main.py) and the lot
controller on the physical model (device.py)."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from .db import Database, DatabaseError
from .rules import decide, normalize_plate, resolve_plate
from .settings import get_settings

log = logging.getLogger("gate_service")

REVIEW_DECISIONS = {"review", "inspect"}


class CheckResult(BaseModel):
    decision: str
    plate_number: str
    confidence: float | None
    decision_reason: str
    gate_event_id: str
    read_millis: int | None = None  # time spent reading the photo
    found_by: str | None = None  # "yolo", "whole-photo" or "none"
    lot: str | None = None  # lot the driver is sent to (allow with lot rules)


async def run_check(
    db: Database, plate: str, confidence: float | None, lot_id: str | None,
    known: list[str] | None = None, lot_checked: bool = False,
) -> CheckResult:
    """Plate (typed or read from a photo) in, saved gate decision out. The lot
    controller passes `known` (fetched while the camera photo was taken) and a
    lot the service chose itself (lot_checked), saving two database round trips."""
    settings = get_settings()
    plate = normalize_plate(plate)
    try:
        # The lot check and the list of known plates are independent: ask both at once.
        lot_ok, known = await asyncio.gather(
            db.lot_exists(lot_id) if lot_id and not lot_checked else asyncio.sleep(0, result=True),
            asyncio.sleep(0, result=known) if known is not None else
            (db.known_plates() if plate else asyncio.sleep(0, result=[])),
        )
        if not lot_ok:
            raise HTTPException(400, "That lot does not exist.")
        # "TST 1274" read from a photo is the stored "TST-1274".
        plate = resolve_plate(plate, known)
        lookups = await db.lookups(plate, known_plates=known)
        now = datetime.now(ZoneInfo(settings.campus_timezone))
        result = decide(
            plate,
            confidence,
            lookups,
            today=now.date(),
            now=now.time(),
            threshold=settings.confidence_threshold,
            spot_check_rate=settings.spot_check_rate,
            rng=random.Random(),
        )
        event_id = await db.record_gate_check(plate, lot_id, confidence, result)
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    return CheckResult(
        decision=result.decision,
        plate_number=plate,
        confidence=confidence,
        decision_reason=result.reason,
        gate_event_id=str(event_id),
        lot=result.lot,
    )


async def keep_review_photo(db: Database, event_id: str, data: bytes) -> None:
    """Runs after the answer is sent, so the gate is not slowed down."""
    from .plate_reader import review_jpeg

    try:
        jpeg = await run_in_threadpool(review_jpeg, data)
        await db.save_review_photo(event_id, jpeg)
    except Exception as error:  # the check is already saved; a missing photo is not fatal
        log.warning("Could not keep the review photo for %s: %s", event_id, error)


class GateSignal:
    """The latest check started from the web app's Gate tab, for the lot controller
    on the model: it shows the same lights and LCD and opens the barrier on "allow",
    as if a car had stopped at its entry beam. Kept in memory (one service process)."""

    def __init__(self) -> None:
        self.seq = 0
        self.state = "idle"  # "checking", "decided" or "failed"
        self.decision: str | None = None
        self.gate_event_id: str | None = None
        self.lot: str | None = None
        self.clear_read = False  # the latest result came from a photo whose plate was read clearly
        self.at = 0.0

    def checking(self) -> None:
        self.seq += 1
        self.state, self.decision, self.gate_event_id, self.lot, self.at = "checking", None, None, None, time.time()
        self.clear_read = False

    def decided(self, result: CheckResult) -> None:
        self.state, self.decision, self.gate_event_id, self.at = "decided", result.decision, result.gate_event_id, time.time()
        self.lot = result.lot
        # A manual open has no confidence: no plate was read.
        self.clear_read = result.decision != "review" and result.confidence is not None

    def failed(self) -> None:
        self.state, self.at = "failed", time.time()

    def as_dict(self) -> dict:
        return {"seq": self.seq, "state": self.state, "decision": self.decision,
                "gate_event_id": self.gate_event_id, "lot": self.lot, "age_seconds": round(time.time() - self.at, 1) if self.at else None}


gate_signal = GateSignal()
