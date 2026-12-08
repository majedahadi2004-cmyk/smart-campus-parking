"""Gate service: reads a plate, applies the permit rules, saves the gate event.

Run from the python folder:
    .venv\\Scripts\\python -m uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import logging
import random
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from . import errors, retention
from .api import router as api_router
from .auth import get_db, require_admin
from .db import Database, DatabaseError
from .rules import decide, normalize_plate, resolve_plate
from .settings import get_settings

settings = get_settings()
errors.setup_logging(settings.log_file)


MAX_PHOTO_BYTES = 8 * 1024 * 1024
log = logging.getLogger("gate_service")


def load_reader():
    """The plate reader, or None when the vision libraries are not installed."""
    try:
        from .plate_reader import PlateReader
    except ImportError as error:
        log.warning("Plate reading is off: %s. Install requirements-vision.txt.", error)
        return None
    return PlateReader()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.reader = await run_in_threadpool(load_reader) if settings.plate_reader else None
    async with httpx.AsyncClient(timeout=15) as client:
        app.state.http = client
        app.state.db = Database(settings, client) if settings.database_ready else None
        cleanup = None
        if app.state.db is not None and settings.photo_cleanup_minutes > 0:
            cleanup = asyncio.create_task(
                retention.run_forever(app.state.db, settings.photo_retention_days, settings.photo_cleanup_minutes)
            )
        yield
        if cleanup:
            cleanup.cancel()


app = FastAPI(
    title="Smart Campus Parking API",
    version="0.2.0",
    description="Gate checks and the staff web app's core actions. Every /api route needs a signed-in, active staff account.",
    lifespan=lifespan,
)
errors.install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Test-Photo", "X-Request-ID", "Location"],
)
app.include_router(api_router)


class CheckResult(BaseModel):
    decision: str
    plate_number: str
    confidence: float | None
    decision_reason: str
    gate_event_id: str
    read_millis: int | None = None  # time spent reading the photo
    found_by: str | None = None  # "yolo", "whole-photo" or "none"


class TypedCheck(BaseModel):
    plate_number: str = Field(max_length=32)
    confidence: float = Field(ge=0, le=1)
    lot_id: str | None = None

    @field_validator("lot_id")
    @classmethod
    def lot_is_uuid(cls, value: str | None) -> str | None:
        if value:
            uuid.UUID(value)
        return value or None


async def run_check(db: Database, plate: str, confidence: float | None, lot_id: str | None) -> CheckResult:
    """Shared by the typed check and (from Phase 2) the photo check."""
    plate = normalize_plate(plate)
    try:
        # The lot check and the list of known plates are independent: ask both at once.
        lot_ok, known = await asyncio.gather(
            db.lot_exists(lot_id) if lot_id else asyncio.sleep(0, result=True),
            db.known_plates() if plate else asyncio.sleep(0, result=[]),
        )
        if not lot_ok:
            raise HTTPException(400, "That lot does not exist.")
        # "TST 1274" read from a photo is the stored "TST-1274".
        plate = resolve_plate(plate, known)
        lookups = await db.lookups(plate, known_plates=known)
        result = decide(
            plate,
            confidence,
            lookups,
            today=date.today(),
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
    )


@app.get("/health")
async def health(request: Request) -> dict:
    reader = getattr(request.app.state, "reader", None)
    return {
        "status": "ok",
        "database": "configured" if settings.database_ready else settings.key_problem,
        "plate_reader": "off" if reader is None else ("yolo + easyocr" if reader.detector else "easyocr (no plate detector)"),
    }


TEST_IMAGES = Path(__file__).resolve().parent.parent / "tests" / "images"


@app.get("/mock-camera/capture")
async def mock_camera_capture(plate: str | None = None) -> Response:
    """Stands in for the ESP32-CAM's /capture: one random synthetic test photo
    (or one for a given plate). Only on when MOCK_CAMERA=true."""
    if not settings.mock_camera:
        raise HTTPException(404, "The mock camera is off. Set MOCK_CAMERA=true in python/.env to use it.")
    photos = sorted(TEST_IMAGES.glob(f"{plate.upper()}__*.jpg" if plate else "*.jpg"))
    if not photos:
        raise HTTPException(404, "No test photos found. Run: .venv\\Scripts\\python tests\\make_test_images.py")
    photo = random.choice(photos)
    return Response(photo.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Test-Photo": photo.name})


@app.post("/check-plate", response_model=CheckResult)
async def check_plate(body: TypedCheck, _admin: str = Depends(require_admin), db: Database = Depends(get_db)) -> CheckResult:
    """Phase 1 test endpoint: a typed plate and confidence instead of a photo."""
    return await run_check(db, body.plate_number, body.confidence, body.lot_id)


REVIEW_DECISIONS = {"review", "inspect"}


async def keep_review_photo(db: Database, event_id: str, data: bytes) -> None:
    """Runs after the answer is sent, so the gate is not slowed down."""
    from .plate_reader import review_jpeg

    try:
        jpeg = await run_in_threadpool(review_jpeg, data)
        await db.save_review_photo(event_id, jpeg)
    except Exception as error:  # the check is already saved; a missing photo is not fatal
        log.warning("Could not keep the review photo for %s: %s", event_id, error)


@app.post("/check-permission", response_model=CheckResult)
async def check_permission(
    request: Request,
    background: BackgroundTasks,
    image: UploadFile = File(...),
    lot_id: str | None = Form(default=None),
    _admin: str = Depends(require_admin),
    db: Database = Depends(get_db),
) -> CheckResult:
    """The endpoint the Gate tab calls: photo in, gate decision out. The photo is
    kept only when the check goes to a security officer (review/inspect)."""
    from .plate_reader import NotAnImage

    reader = getattr(request.app.state, "reader", None)
    if reader is None:
        raise HTTPException(503, "Plate reading is not installed on the service. Install requirements-vision.txt and restart it.")
    if lot_id:
        try:
            uuid.UUID(lot_id)
        except ValueError as error:
            raise HTTPException(400, "lot_id is not a valid ID.") from error
    data = await image.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "The photo is larger than 8 MB.")
    try:
        read = await run_in_threadpool(reader.read, data)
    except NotAnImage as error:
        raise HTTPException(400, str(error)) from error
    result = await run_check(db, read.plate, read.confidence, lot_id or None)
    result.read_millis = read.millis
    result.found_by = read.found_by
    if settings.save_review_photos and result.decision in REVIEW_DECISIONS:
        background.add_task(keep_review_photo, db, result.gate_event_id, data)
    return result
