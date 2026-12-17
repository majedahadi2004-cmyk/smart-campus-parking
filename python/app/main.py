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
from pathlib import Path

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from . import errors, retention
from .api import router as api_router
from .auth import get_db, require_admin
from .db import Database
from .device import router as device_router
from .gate import REVIEW_DECISIONS, CheckResult, gate_signal, keep_review_photo, run_check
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
app.include_router(device_router)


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


@app.get("/health")
async def health(request: Request) -> dict:
    reader = getattr(request.app.state, "reader", None)
    return {
        "status": "ok",
        "database": "configured" if settings.database_ready else settings.key_problem,
        "plate_reader": "off" if reader is None else ("yolo + easyocr" if reader.detector else "easyocr (no plate detector)"),
    }


TEST_IMAGES = Path(__file__).resolve().parent.parent / "tests" / "images"


_forecast_model = None


@app.get("/forecast")
async def forecast(hours: int = 12, db: Database = Depends(get_db)) -> dict:
    """Public, like the driver page's lot counts: predicted occupancy per lot for
    the next hours (counts only, no plates). Trained on synthetic history built
    from the class timetable (python/forecast/EVALUATION.md); the current count
    corrects the first hours."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from . import forecast as fc
    from .db import DatabaseError

    global _forecast_model
    hours = min(max(hours, 1), 24)
    if _forecast_model is None:
        _forecast_model = await run_in_threadpool(fc.default_model)
    try:
        lots = await db.lots_by_name()
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    now = datetime.now(ZoneInfo(settings.campus_timezone))
    out = []
    for name in sorted(lots):
        if name not in fc.LOTS:
            continue
        lot = lots[name]
        out.append({"lot": name, "hours": fc.predict(name, now.replace(tzinfo=None), hours, capacity=lot["capacity"], observed=lot["occupied_count"], model=_forecast_model)})
    return {"generated_at": now.isoformat(timespec="minutes"), "basis": "synthetic history from the class timetable", "lots": out}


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
    gate_signal.checking()  # the model's gate shows "checking" too
    known_task = asyncio.ensure_future(db.known_plates())  # fetched while the photo is read (speed)
    try:
        read = await run_in_threadpool(reader.read, data)
        known = await known_task
        result = await run_check(db, read.plate, read.confidence, lot_id or None, known=known)
    except NotAnImage as error:
        known_task.cancel()
        gate_signal.failed()
        raise HTTPException(400, str(error)) from error
    except Exception:
        known_task.cancel()
        gate_signal.failed()
        raise
    gate_signal.decided(result)  # the model's gate follows: barrier up only on "allow"
    result.read_millis = read.millis
    result.found_by = read.found_by
    if settings.save_review_photos and result.decision in REVIEW_DECISIONS:
        background.add_task(keep_review_photo, db, result.gate_event_id, data)
    return result
