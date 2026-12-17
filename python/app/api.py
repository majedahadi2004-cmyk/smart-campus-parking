"""The /api routes: the staff web app's core use cases, checked on the server.

Each route
  1. checks sign-in and role (auth.require_role)            → 401 / 403
  2. validates the input with a pydantic model             → 400 with field messages
  3. applies the business rule (e.g. one current pass per plate) → 400 / 404 / 409
  4. saves through PostgREST as the signed-in user, so row-level security
     applies as a second check (userdb.UserDB).

Who may do what (same as the web app's tabs and the database policies):
  visitor passes  admin, security, staff
  vehicles, permits, staff accounts  admin
  reviews  admin, security
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from .auth import Staff, current_staff, get_db, require_role
from .db import Database
from .rules import normalize_plate
from .userdb import UserDB

log = logging.getLogger("api")
router = APIRouter(prefix="/api")

PLATE = re.compile(r"^[A-Z0-9][A-Z0-9 -]{0,14}[A-Z0-9]$")
PLATE_HELP = "Use 2 to 16 letters, digits, spaces or dashes, starting and ending with a letter or digit."

ANY_STAFF = require_role("admin", "security", "staff")
ADMIN = require_role("admin")
REVIEWERS = require_role("admin", "security")


def user_db(request: Request, staff: Staff = Depends(current_staff)) -> UserDB:
    from .settings import get_settings

    settings = get_settings()
    return UserDB(settings.supabase_url, settings.supabase_publishable_key, staff.token, request.app.state.http)


def check_uuid(value: str, what: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as error:
        raise HTTPException(400, f"{what} is not a valid ID.") from error


def clean_plate(value: str) -> str:
    plate = normalize_plate(value)
    if not plate:
        raise ValueError("Enter a plate number, for example TST-1274.")
    if not PLATE.match(plate):
        raise ValueError(PLATE_HELP)
    return plate


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=200)


# ---------------------------------------------------------------- me


@router.get("/me")
async def me(staff: Staff = Depends(current_staff)) -> dict:
    """Who is signed in, and their role. Any active staff account."""
    return {"user_id": staff.user_id, "role": staff.role}


# ---------------------------------------------------------------- visitor passes (UC-08)


class NewPass(Strict):
    plate_number: str = Field(max_length=32)
    valid_from: AwareDatetime
    valid_until: AwareDatetime

    @field_validator("plate_number")
    @classmethod
    def plate_ok(cls, value: str) -> str:
        return clean_plate(value)

    @model_validator(mode="after")
    def end_after_start(self):
        if self.valid_until <= self.valid_from:
            raise ValueError("valid_until must be after valid_from.")
        if self.valid_until <= datetime.now(timezone.utc):
            raise ValueError("valid_until must be in the future.")
        return self


class ExtendPass(Strict):
    valid_until: AwareDatetime


PASS_FIELDS = "id,plate_number,valid_from,valid_until,host_id,profiles(display_name)"


@router.get("/passes")
async def list_passes(
    active: bool = Query(default=False, description="Only passes valid right now"),
    _: Staff = Depends(ANY_STAFF),
    db: UserDB = Depends(user_db),
) -> list[dict]:
    params = {"select": PASS_FIELDS, "order": "valid_from.desc", "limit": "200"}
    if active:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        params["and"] = f"(valid_from.lte.{now},valid_until.gte.{now})"
    return await db.select("visitor_passes", params)


@router.post("/passes", status_code=201)
async def create_pass(body: NewPass, response: Response, staff: Staff = Depends(ANY_STAFF), db: UserDB = Depends(user_db)) -> dict:
    """Issues a pass with the caller as host. A plate with a current or upcoming
    pass gets 409 with that pass, so the app can offer to extend it (UC-08 5b)."""
    now = datetime.now(timezone.utc).isoformat()
    current = await db.select(
        "visitor_passes",
        {"plate_number": f"eq.{body.plate_number}", "valid_until": f"gte.{now}", "select": PASS_FIELDS,
         "order": "valid_until.desc", "limit": "1"},
    )
    if current:
        raise HTTPException(409, f"{body.plate_number} already has a current pass (id {current[0]['id']}). Extend it instead.")
    row = await db.insert(
        "visitor_passes",
        {"plate_number": body.plate_number, "valid_from": body.valid_from.isoformat(),
         "valid_until": body.valid_until.isoformat(), "host_id": staff.user_id},
        select=PASS_FIELDS,
    )
    log.info("pass created id=%s by=%s", row["id"], staff.user_id[:8])
    response.headers["Location"] = f"/api/passes/{row['id']}"
    return row


@router.get("/passes/current")
async def current_pass(plate: str = Query(max_length=32), _: Staff = Depends(ANY_STAFF), db: UserDB = Depends(user_db)) -> dict | None:
    """The current or upcoming pass for a plate, or null."""
    try:
        plate = clean_plate(plate)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    now = datetime.now(timezone.utc).isoformat()
    rows = await db.select(
        "visitor_passes",
        {"plate_number": f"eq.{plate}", "valid_until": f"gte.{now}", "select": PASS_FIELDS, "order": "valid_until.desc", "limit": "1"},
    )
    return rows[0] if rows else None


@router.patch("/passes/{pass_id}")
async def extend_pass(pass_id: str, body: ExtendPass, staff: Staff = Depends(ANY_STAFF), db: UserDB = Depends(user_db)) -> dict:
    pass_id = check_uuid(pass_id, "pass_id")
    rows = await db.select("visitor_passes", {"id": f"eq.{pass_id}", "select": "id,valid_until"})
    if not rows:
        raise HTTPException(404, "That visitor pass was not found.")
    if body.valid_until <= datetime.fromisoformat(rows[0]["valid_until"]):
        raise HTTPException(400, "The new end time must be later than the current end time.")
    updated = await db.update("visitor_passes", {"id": f"eq.{pass_id}"}, {"valid_until": body.valid_until.isoformat()}, select=PASS_FIELDS)
    if not updated:
        raise HTTPException(403, "Your role is not allowed to change this pass.")
    log.info("pass extended id=%s by=%s", pass_id, staff.user_id[:8])
    return updated[0]


# ---------------------------------------------------------------- vehicles and permits (UC-04)


class PermitType(str, Enum):
    student = "student"
    faculty = "faculty"
    staff = "staff"


class PermitStatus(str, Enum):
    active = "active"
    suspended = "suspended"
    revoked = "revoked"


class NewVehicle(Strict):
    plate_number: str = Field(max_length=32)
    @field_validator("plate_number")
    @classmethod
    def plate_ok(cls, value: str) -> str:
        return clean_plate(value)


class NewPermit(Strict):
    permit_type: PermitType
    valid_from: date
    valid_until: date

    @model_validator(mode="after")
    def end_not_before_start(self):
        if self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from.")
        return self


class PermitChange(Strict):
    status: PermitStatus


VEHICLE_FIELDS = "id,plate_number,created_at,vehicle_permits(id,permit_type,status,valid_from,valid_until)"
PERMIT_FIELDS = "id,vehicle_id,permit_type,status,valid_from,valid_until"


@router.get("/vehicles")
async def list_vehicles(
    plate: Annotated[str | None, Query(max_length=32, description="Part of a plate to search for")] = None,
    _: Staff = Depends(ADMIN),
    db: UserDB = Depends(user_db),
) -> list[dict]:
    params = {"select": VEHICLE_FIELDS, "order": "plate_number", "limit": "100"}
    search = re.sub(r"[^A-Z0-9 -]", "", normalize_plate(plate))
    if search:
        params["plate_number"] = f"ilike.*{search}*"
    return await db.select("vehicles", params)


@router.post("/vehicles", status_code=201)
async def create_vehicle(body: NewVehicle, response: Response, staff: Staff = Depends(ADMIN), db: UserDB = Depends(user_db)) -> dict:
    row = await db.insert(
        "vehicles", {"plate_number": body.plate_number}, select=VEHICLE_FIELDS,
        messages={"23505": f"{body.plate_number} is already registered."},
    )
    log.info("vehicle created id=%s by=%s", row["id"], staff.user_id[:8])
    response.headers["Location"] = f"/api/vehicles/{row['id']}"
    return row


@router.post("/vehicles/{vehicle_id}/permits", status_code=201)
async def create_permit(vehicle_id: str, body: NewPermit, staff: Staff = Depends(ADMIN), db: UserDB = Depends(user_db)) -> dict:
    vehicle_id = check_uuid(vehicle_id, "vehicle_id")
    if not await db.select("vehicles", {"id": f"eq.{vehicle_id}", "select": "id"}):
        raise HTTPException(404, "That vehicle was not found.")
    row = await db.insert(
        "vehicle_permits",
        {"vehicle_id": vehicle_id, "permit_type": body.permit_type.value, "status": "active",
         "valid_from": body.valid_from.isoformat(), "valid_until": body.valid_until.isoformat()},
        select=PERMIT_FIELDS,
    )
    log.info("permit created id=%s by=%s", row["id"], staff.user_id[:8])
    return row


@router.patch("/permits/{permit_id}")
async def change_permit(permit_id: str, body: PermitChange, staff: Staff = Depends(ADMIN), db: UserDB = Depends(user_db)) -> dict:
    """Suspend, reactivate or cancel (revoke). A cancelled permit stays cancelled."""
    permit_id = check_uuid(permit_id, "permit_id")
    rows = await db.select("vehicle_permits", {"id": f"eq.{permit_id}", "select": "id,status"})
    if not rows:
        raise HTTPException(404, "That permit was not found.")
    if rows[0]["status"] == "revoked":
        raise HTTPException(409, "This permit is cancelled. Add a new permit instead.")
    updated = await db.update("vehicle_permits", {"id": f"eq.{permit_id}"}, {"status": body.status.value}, select=PERMIT_FIELDS)
    log.info("permit %s id=%s by=%s", body.status.value, permit_id, staff.user_id[:8])
    return updated[0]


# ---------------------------------------------------------------- security reviews (UC-06)


class Outcome(str, Enum):
    allow = "allow"
    deny = "deny"


class Decision(Strict):
    decision: Outcome
    note: str | None = Field(default=None, max_length=2000)
    corrected_plate: str | None = Field(default=None, max_length=32)

    @field_validator("corrected_plate")
    @classmethod
    def plate_ok(cls, value: str | None) -> str | None:
        return clean_plate(value) if value and value.strip() else None


REVIEW_FIELDS = (
    "id,final_decision,notes,reviewed_at,"
    "gate_events(id,plate_number,confidence,decision,decision_reason,occurred_at,photo_path,parking_lots(name))"
)


@router.get("/reviews")
async def list_reviews(
    status: Annotated[str, Query(pattern="^(open|decided|all)$")] = "open",
    _: Staff = Depends(REVIEWERS),
    db: UserDB = Depends(user_db),
) -> list[dict]:
    params = {"select": REVIEW_FIELDS, "order": "gate_events(occurred_at).asc,id", "limit": "200"}
    if status == "open":
        params["final_decision"] = "is.null"
    elif status == "decided":
        params["final_decision"] = "not.is.null"
    return await db.select("security_reviews", params)


@router.get("/reviews/{review_id}")
async def get_review(review_id: str, _: Staff = Depends(REVIEWERS), db: UserDB = Depends(user_db)) -> dict:
    review_id = check_uuid(review_id, "review_id")
    rows = await db.select("security_reviews", {"id": f"eq.{review_id}", "select": REVIEW_FIELDS})
    if not rows:
        raise HTTPException(404, "That review was not found.")
    return rows[0]


@router.post("/reviews/{review_id}/decision")
async def decide_review(review_id: str, body: Decision, staff: Staff = Depends(REVIEWERS), db: UserDB = Depends(user_db)) -> dict:
    """Allow or deny an open review, optionally correcting the plate. Only one
    officer can decide a case: a second decision gets 409."""
    review_id = check_uuid(review_id, "review_id")
    saved = await db.rpc(
        "decide_review",
        {"review_id": review_id, "decision": body.decision.value, "note": (body.note or "").strip() or None,
         "corrected_plate": body.corrected_plate},
    )
    if saved is not True:
        raise HTTPException(409, "Another officer already decided this case.")
    log.info("review decided id=%s outcome=%s by=%s", review_id, body.decision.value, staff.user_id[:8])
    return {"review_id": review_id, "final_decision": body.decision.value, "saved": True}


# ---------------------------------------------------------------- staff accounts (UC-10)


class Role(str, Enum):
    admin = "admin"
    security = "security"
    staff = "staff"


class NewStaff(Strict):
    user_id: uuid.UUID
    display_name: str = Field(min_length=1, max_length=120)
    role: Role

    @field_validator("display_name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter the name to show in the app.")
        return value.strip()


class StaffChange(Strict):
    role: Role | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def something_to_change(self):
        if self.role is None and self.is_active is None:
            raise ValueError("Send role, is_active or both.")
        return self


STAFF_FIELDS = "user_id,display_name,role,is_active"


@router.get("/staff")
async def list_staff(_: Staff = Depends(ADMIN), db: UserDB = Depends(user_db)) -> list[dict]:
    return await db.select("profiles", {"select": STAFF_FIELDS, "order": "display_name"})


@router.post("/staff", status_code=201)
async def create_staff(body: NewStaff, staff: Staff = Depends(ADMIN), db: UserDB = Depends(user_db)) -> dict:
    row = await db.insert(
        "profiles",
        {"user_id": str(body.user_id), "display_name": body.display_name, "role": body.role.value, "is_active": True},
        select=STAFF_FIELDS,
        messages={
            "23503": "No login with this ID exists yet. Create or invite the user in Supabase first.",
            "23505": "This user already has a staff profile.",
        },
    )
    log.info("staff profile created user=%s role=%s by=%s", row["user_id"][:8], row["role"], staff.user_id[:8])
    return row


@router.patch("/staff/{user_id}")
async def change_staff(user_id: str, body: StaffChange, staff: Staff = Depends(ADMIN), db: UserDB = Depends(user_db)) -> dict:
    user_id = check_uuid(user_id, "user_id")
    if user_id == staff.user_id:
        raise HTTPException(403, "You cannot change your own role or access.")
    changes = body.model_dump(exclude_none=True, mode="json")
    updated = await db.update("profiles", {"user_id": f"eq.{user_id}"}, changes, select=STAFF_FIELDS)
    if not updated:
        raise HTTPException(404, "That staff profile was not found.")
    log.info("staff profile changed user=%s fields=%s by=%s", user_id[:8], ",".join(changes), staff.user_id[:8])
    return updated[0]


# ----- manual barrier open (security gate screen) -----


class ManualOpen(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    reason: str = Field(min_length=3, max_length=200, description="Why the barrier is opened by hand")
    plate_number: str | None = Field(default=None, max_length=32, description="The car's plate, if known")


@router.post("/gate/manual-open", status_code=201)
async def manual_open(body: ManualOpen, staff: Staff = Depends(REVIEWERS), service_db: Database = Depends(get_db)) -> dict:
    """A security officer or admin opens the barrier by hand (a misread plate never
    locks anyone out). Saved as an "allow" gate event naming the officer and the
    reason; the model's gate opens through the same signal as a Gate tab check."""
    from .db import DatabaseError
    from .gate import CheckResult, gate_signal
    from .rules import ALLOW, Decision as GateDecision

    plate = normalize_plate(body.plate_number) or "MANUAL OPEN"
    try:
        rows = await service_db._get("profiles", {"user_id": f"eq.{staff.user_id}", "select": "display_name"})
        name = rows[0]["display_name"] if rows else staff.role
        decision = GateDecision(ALLOW, f"Manual open by {name}: {body.reason}")
        event_id = await service_db.record_gate_check(plate, None, None, decision)
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    result = CheckResult(decision=ALLOW, plate_number=plate, confidence=None, decision_reason=decision.reason, gate_event_id=str(event_id))
    gate_signal.checking()
    gate_signal.decided(result)
    log.info("manual open event=%s by=%s", str(event_id)[:8], staff.user_id[:8])
    return {"gate_event_id": str(event_id), "decision": ALLOW, "decision_reason": decision.reason}


# ----- violation reports (database/violations.sql) -----


class ViolationType(str, Enum):
    no_permit = "no_permit"
    wrong_lot = "wrong_lot"
    outside_hours = "outside_hours"
    blocking = "blocking"
    other = "other"


class NewViolation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    plate_number: str = Field(min_length=2, max_length=32)
    violation_type: ViolationType
    lot_id: uuid.UUID | None = None
    note: str | None = Field(default=None, max_length=500)

    @field_validator("plate_number")
    @classmethod
    def plate_ok(cls, value: str) -> str:
        value = normalize_plate(value)
        if not re.fullmatch(r"[A-Z0-9 -]{2,16}", value):
            raise ValueError("Use 2 to 16 letters, digits, spaces or dashes.")
        return value


VIOLATION_FIELDS = "id,plate_number,violation_type,note,photo_path,occurred_at,reported_by,parking_lots(name),profiles(display_name)"


@router.get("/violations")
async def list_violations(_: Staff = Depends(REVIEWERS), db: UserDB = Depends(user_db)) -> list[dict]:
    return await db.select("violations", {"select": VIOLATION_FIELDS, "order": "occurred_at.desc", "limit": "100"})


@router.post("/violations", status_code=201)
async def report_violation(
    body: NewViolation, response: Response, staff: Staff = Depends(REVIEWERS),
    db: UserDB = Depends(user_db), service_db: Database = Depends(get_db),
) -> dict:
    """Saved in the officer's own name (row-level security checks reported_by)."""
    from .db import DatabaseError

    try:
        vehicle_id = await service_db.vehicle_id_for_plate(body.plate_number)
    except DatabaseError:
        vehicle_id = None  # the report still counts without the link
    row = await db.insert(
        "violations",
        {
            "plate_number": body.plate_number,
            "violation_type": body.violation_type.value,
            "lot_id": str(body.lot_id) if body.lot_id else None,
            "note": body.note or None,
            "vehicle_id": vehicle_id,
            "reported_by": staff.user_id,
        },
        select=VIOLATION_FIELDS,
    )
    response.headers["Location"] = f"/api/violations/{row['id']}"
    log.info("violation reported id=%s type=%s by=%s", row["id"][:8], row["violation_type"], staff.user_id[:8])
    return row


@router.post("/violations/{violation_id}/photo")
async def violation_photo(
    violation_id: str, request: Request, staff: Staff = Depends(REVIEWERS),
    db: UserDB = Depends(user_db), service_db: Database = Depends(get_db),
) -> dict:
    """Body: the photo (image/jpeg or image/png), at most 8 MB. Shrunk like review photos."""
    from fastapi.concurrency import run_in_threadpool

    from .db import DatabaseError

    violation_id = check_uuid(violation_id, "violation_id")
    if not await db.select("violations", {"id": f"eq.{violation_id}", "select": "id"}):
        raise HTTPException(404, "That violation was not found.")
    data = await request.body()
    if not data:
        raise HTTPException(400, "Send the photo as the request body.")
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "The photo is larger than 8 MB.")
    try:
        from .plate_reader import review_jpeg

        jpeg = await run_in_threadpool(review_jpeg, data)
    except Exception as error:
        raise HTTPException(400, "The file is not a photo that can be read.") from error
    try:
        path = await service_db.save_violation_photo(violation_id, jpeg)
    except DatabaseError as error:
        raise HTTPException(502, str(error)) from error
    return {"photo_path": path}
