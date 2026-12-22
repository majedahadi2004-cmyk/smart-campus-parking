"""Routes for the lot controller on the physical model (hardware/lot_controller).

The controller is not a signed-in user: it sends DEVICE_KEY (python/.env, and
hardware/lot_controller/wifi_secrets.h) in the X-Device-Key header.

    POST /device/lots                 bay counts per lot -> occupied_count + sensor_events
    POST /device/gate/entry           car at the gate -> photo from the ESP32-CAM -> decision
    GET  /device/gate/signal          the latest check started from the web app's Gate tab
    GET  /device/gate/{gate_event_id} a review's outcome once security has decided
    POST /device/gate/{gate_event_id}/parked    the lot an allowed car parked in
    POST /device/gate/{gate_event_id}/replaced  an unreadable check a retake replaced
"""

from __future__ import annotations

import asyncio

import secrets
import uuid

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from .auth import get_db
from .db import Database, DatabaseError
from .gate import REVIEW_DECISIONS, gate_signal, keep_review_photo, run_check
from .settings import get_settings

router = APIRouter(prefix="/device", tags=["device"])

MAX_PHOTO_BYTES = 8 * 1024 * 1024


def require_device(x_device_key: str | None = Header(default=None)) -> None:
    expected = get_settings().device_key
    if not expected:
        raise HTTPException(503, "The device routes are off. Set DEVICE_KEY in python/.env and restart the service.")
    if not x_device_key or not secrets.compare_digest(x_device_key, expected):
        raise HTTPException(401, "Wrong or missing device key.")


class LotCount(BaseModel):
    name: str = Field(max_length=60)
    occupied: int = Field(ge=0)


class LotReport(BaseModel):
    lots: list[LotCount] = Field(max_length=20)


@router.post("/lots", dependencies=[Depends(require_device)])
async def report_lots(body: LotReport, db: Database = Depends(get_db)) -> dict:
    """The bay sensors' counts. Each change is saved as occupied_count, plus one
    sensor_events row per car that came in or left."""
    try:
        lots = await db.lots_by_name()
        saved = []
        for report in body.lots:
            lot = lots.get(report.name)
            if lot is None:
                raise HTTPException(400, f"No lot is called {report.name!r}.")
            occupied = min(report.occupied, lot["capacity"])  # the database refuses more than capacity
            change = occupied - lot["occupied_count"]
            if change:
                await db.set_occupancy(lot["id"], occupied)
                await db.add_sensor_events(lot["id"], "entry" if change > 0 else "exit", abs(change))
            saved.append({"name": report.name, "occupied": occupied, "capacity": lot["capacity"], "change": change})
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    return {"lots": saved}


async def take_photo(request: Request) -> bytes:
    """A photo from the ESP32-CAM, or a test photo when MOCK_CAMERA is on and no camera is set."""
    settings = get_settings()
    client: httpx.AsyncClient = request.app.state.http
    if settings.camera_url:
        url = settings.camera_url
    elif settings.mock_camera:
        url = str(request.url_for("mock_camera_capture"))
    else:
        raise HTTPException(503, "No camera: set CAMERA_URL (or MOCK_CAMERA=true) in python/.env.")
    try:
        response = await client.get(url, timeout=10)
    except httpx.HTTPError as error:
        raise HTTPException(504, f"The camera did not answer ({type(error).__name__}).") from error
    if response.status_code != 200 or not response.content:
        raise HTTPException(502, f"The camera answered HTTP {response.status_code}.")
    if len(response.content) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "The camera photo is larger than 8 MB.")
    return response.content


@router.post("/gate/entry", dependencies=[Depends(require_device)])
async def gate_entry(request: Request, background: BackgroundTasks, db: Database = Depends(get_db)) -> dict:
    """A car broke the entry beam: photo, plate, rules, saved event. The
    controller opens the barrier only on "allow"."""
    from .plate_reader import NotAnImage

    settings = get_settings()
    reader = getattr(request.app.state, "reader", None)
    if reader is None:
        raise HTTPException(503, "Plate reading is not installed on the service. Install requirements-vision.txt and restart it.")
    # Speed (NFR-01): the database is far away (~0.3 s a call), so the known
    # plates and the gate's lot are fetched while the photo is taken and read.
    prefetch = asyncio.gather(
        db.known_plates(),
        db.lots_by_name() if settings.gate_lot_name else asyncio.sleep(0, result={}),
    )
    try:
        data = await take_photo(request)
        try:
            read = await run_in_threadpool(reader.read, data)
        except NotAnImage as error:
            raise HTTPException(502, f"The camera photo could not be read: {error}") from error
    except BaseException:
        prefetch.cancel()
        raise
    try:
        known, lots = await prefetch
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    lot = lots.get(settings.gate_lot_name) if settings.gate_lot_name else None
    lot_id = lot["id"] if lot else None
    result = await run_check(db, read.plate, read.confidence, lot_id, known=known, lot_checked=True)
    if settings.save_review_photos and result.decision in REVIEW_DECISIONS:
        background.add_task(keep_review_photo, db, result.gate_event_id, data)
    # Short answer for the controller; no plate number goes back to the device.
    return {"decision": result.decision, "gate_event_id": result.gate_event_id, "lot": result.lot}


@router.get("/gate/signal", dependencies=[Depends(require_device)])
async def gate_signal_status() -> dict:
    """The controller asks this about once a second: a new seq means the Gate tab
    started a check, and the controller then acts as if a car were at the beam."""
    return gate_signal.as_dict()


@router.get("/gate/{gate_event_id}", dependencies=[Depends(require_device)])
async def gate_status(gate_event_id: str, db: Database = Depends(get_db)) -> dict:
    """For a car waiting on a review: "pending", then the officer's "allow" or "deny";
    "gone" if the gate check was deleted."""
    try:
        uuid.UUID(gate_event_id)
    except ValueError as error:
        raise HTTPException(400, "gate_event_id is not a valid ID.") from error
    try:
        outcome = await db.review_outcome(gate_event_id)
        if outcome is None and await db.gate_event_decision(gate_event_id) is None:
            return {"status": "gone"}  # the gate check was deleted: the gate stops waiting
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    return {"status": outcome or "pending"}


class Parked(BaseModel):
    lot: str = Field(min_length=1, max_length=60)


@router.post("/gate/{gate_event_id}/parked", dependencies=[Depends(require_device)])
async def gate_parked(gate_event_id: str, body: Parked, db: Database = Depends(get_db)) -> dict:
    """After an allowed car passes the barrier, the first bay that becomes taken is
    taken to be that car's: its lot is saved on the gate event (shown in Activity).
    A best guess on the model: two cars close together can be swapped."""
    try:
        uuid.UUID(gate_event_id)
    except ValueError as error:
        raise HTTPException(400, "gate_event_id is not a valid ID.") from error
    try:
        lots = await db.lots_by_name()
        if body.lot not in lots:
            raise HTTPException(400, f"Unknown lot: {body.lot}")
        decision = await db.gate_event_decision(gate_event_id)
        if decision is None:
            raise HTTPException(404, "No such gate check.")
        if decision != "allow" and await db.review_outcome(gate_event_id) != "allow":
            raise HTTPException(409, "Only an allowed car can be parked.")
        await db.set_parked_lot(gate_event_id, lots[body.lot]["id"])
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    return {"lot": body.lot}


@router.post("/gate/{gate_event_id}/replaced", dependencies=[Depends(require_device)])
async def gate_replaced(gate_event_id: str, db: Database = Depends(get_db)) -> dict:
    """The controller calls this after any Gate tab result for a car on PLEASE WAIT.
    The first check is removed from the review list only if the new photo gave a clear
    read, and the first read was unclear ("review") and is still undecided. An "inspect"
    case stays, and so does the first check after a manual open or a second unclear photo."""
    try:
        uuid.UUID(gate_event_id)
    except ValueError as error:
        raise HTTPException(400, "gate_event_id is not a valid ID.") from error
    if not gate_signal.clear_read:
        return {"removed": False}
    try:
        removed = await db.remove_unclear_check(gate_event_id)
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    return {"removed": removed}
