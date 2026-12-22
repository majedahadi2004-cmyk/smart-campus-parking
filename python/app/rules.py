"""Gate decision rules (PYTHON_PROMPT.md section 7).

Everything here is pure: no camera, no database, no clock. The caller passes in
what it looked up, so every rule can be tested on its own.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time

ALLOW, DENY, REVIEW, INSPECT = "allow", "deny", "review", "inspect"

REASON_UNCLEAR = "Plate read was unclear"
REASON_PASS = "Plate matches a valid visitor pass"
REASON_PERMIT = "Plate matches an active permit"
REASON_REVOKED = "Permit has been revoked"
REASON_SUSPENDED = "Permit is suspended - security check required"
REASON_EXPIRED = "Permit has expired - security check required"
REASON_NOT_YET = "Permit is not valid yet"
REASON_SPOT = "Random security spot check"
REASON_PARTIAL = "Only part of a plate was read"
REASON_NOT_FOUND = "No permit or visitor pass found"
REASON_NO_LOT = "No lot allows {type} permits"
REASON_HOURS = "{type} permits may not park at this hour ({hours})"
REASON_FULL = "Every lot open to {type} permits is full"


def normalize_plate(text: str | None) -> str:
    """Upper-case, trimmed, single spaces: the one form used for reading and matching."""
    return re.sub(r"\s+", " ", (text or "").strip().upper())


def compact(plate: str | None) -> str:
    """Plate without spaces or dashes, for matching an OCR read like "TST 1274" to "TST-1274"."""
    return re.sub(r"[\s-]", "", normalize_plate(plate))


# Characters OCR often swaps on plates.
_LOOKALIKES = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8"})


def loose(plate: str | None) -> str:
    """Compact form with look-alike letters folded into digits (O→0, I→1, …)."""
    return compact(plate).translate(_LOOKALIKES)


def resolve_plate(read: str, known_plates: list[str]) -> str:
    """The stored form of a read plate. Tries an exact match, then ignoring spaces
    and dashes, then also ignoring look-alike characters. A looser step is used
    only when exactly one known plate fits; otherwise the read plate is returned."""
    read = normalize_plate(read)
    if not read or read in known_plates:
        return read
    for key in (compact, loose):
        hits = {p for p in known_plates if key(p) == key(read)}
        if len(hits) == 1:
            return hits.pop()
        if len(hits) > 1:
            return read
    return read


@dataclass(frozen=True)
class Permit:
    id: str
    permit_type: str
    status: str  # active | suspended | revoked
    valid_from: date
    valid_until: date


@dataclass(frozen=True)
class Vehicle:
    id: str
    plate_number: str
    permits: tuple[Permit, ...] = ()


@dataclass(frozen=True)
class VisitorPass:
    id: str
    plate_number: str
    valid_from: datetime
    valid_until: datetime


@dataclass(frozen=True)
class LotRule:
    """One row of permit_type_lots, with the lot's counts."""

    permit_type: str
    lot_name: str
    allowed_from: time
    allowed_to: time  # time.max stands for 24:00
    capacity: int
    occupied: int

    @property
    def free(self) -> int:
        return max(self.capacity - self.occupied, 0)

    def open_at(self, now: time) -> bool:
        return self.allowed_from <= now < self.allowed_to or (self.allowed_to == time.max and now >= self.allowed_from)


@dataclass(frozen=True)
class Decision:
    decision: str
    reason: str
    vehicle_id: str | None = None
    permit_id: str | None = None
    visitor_pass_id: str | None = None
    lot: str | None = None  # the lot the driver is sent to (allow only)


@dataclass
class Lookups:
    """What the database said about this plate."""

    vehicle: Vehicle | None = None
    valid_pass: VisitorPass | None = None  # a pass valid right now, if any
    known_plates: list[str] = field(default_factory=list)  # every registered plate
    # Every row of permit_type_lots. Empty: no lot or hour rules, any permit
    # may use any lot at any time (how the system worked before 17 Dec 2026).
    lot_rules: list[LotRule] = field(default_factory=list)


def _hhmm(t: time) -> str:
    return "24:00" if t == time.max else t.strftime("%H:%M")


def choose_lot(permit_type: str, rules: list[LotRule], now: time) -> tuple[str | None, str | None]:
    """(lot, None) for the open allowed lot with the most free spaces, or
    (None, reason) when the permit type has no lot, none open now, or all full.
    No rules at all: (None, None), meaning no restriction."""
    if not rules:
        return None, None
    label = permit_type.capitalize()
    mine = [r for r in rules if r.permit_type == permit_type]
    if not mine:
        return None, REASON_NO_LOT.format(type=label)
    open_now = [r for r in mine if r.open_at(now)]
    if not open_now:
        hours = ", ".join(sorted({f"{_hhmm(r.allowed_from)}-{_hhmm(r.allowed_to)}" for r in mine}))
        return None, REASON_HOURS.format(type=label, hours=hours)
    best = min(open_now, key=lambda r: (-r.free, r.lot_name))
    if best.free <= 0:
        return None, REASON_FULL.format(type=label)
    return best.lot_name, None


def best_permit(permits: tuple[Permit, ...], today: date) -> Permit | None:
    """An active, in-date permit wins; otherwise the most recent one."""
    if not permits:
        return None
    for permit in sorted(permits, key=lambda p: p.valid_until, reverse=True):
        if permit.status == "active" and permit.valid_from <= today <= permit.valid_until:
            return permit
    return max(permits, key=lambda p: (p.valid_from, p.valid_until))


def edit_distance_is_one(a: str, b: str) -> bool:
    """True when b is a with exactly one character changed, added or removed."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    for i in range(len(long_)):
        if long_[:i] + long_[i + 1 :] == short:
            return True
    return False


def near_match(plate: str, known_plates: list[str]) -> str | None:
    """The single registered plate one character away, or None (none, or several)."""
    plate = normalize_plate(plate)
    hits = {p for p in (normalize_plate(k) for k in known_plates) if edit_distance_is_one(plate, p)}
    return hits.pop() if len(hits) == 1 else None


PARTIAL_MIN = 3  # shorter pieces say too little about which plate it was


def partial_matches(plate: str, known_plates: list[str]) -> list[str]:
    """Registered plates that contain this read as one piece ("2644" or "TST-26" for
    TST-2644): the photo probably cut the plate off. Spaces and dashes are ignored."""
    piece = compact(plate)
    if len(piece) < PARTIAL_MIN:
        return []
    return sorted({normalize_plate(k) for k in known_plates if piece in compact(k) and len(piece) < len(compact(k))})


def decide(
    plate: str,
    confidence: float | None,
    lookups: Lookups,
    *,
    today: date,
    now: time | None = None,
    threshold: float = 0.70,
    spot_check_rate: float = 0.0,
    rng: random.Random | None = None,
) -> Decision:
    plate = normalize_plate(plate)

    # 1. Nothing readable, or not sure enough: a security officer checks the photo.
    if not plate or confidence is None or confidence < threshold:
        return Decision(REVIEW, REASON_UNCLEAR)

    # 2. A visitor pass valid right now.
    if lookups.valid_pass is not None:
        return Decision(ALLOW, REASON_PASS, visitor_pass_id=lookups.valid_pass.id)

    vehicle = lookups.vehicle
    permit = best_permit(vehicle.permits, today) if vehicle else None
    if vehicle and permit:
        links = {"vehicle_id": vehicle.id, "permit_id": permit.id}
        in_date = permit.valid_from <= today <= permit.valid_until
        # 3. Active and in date (with an optional random spot check), then the
        #    lot and hour rules: the driver is sent to an allowed lot with space.
        if permit.status == "active" and in_date:
            lot, refused = choose_lot(permit.permit_type, lookups.lot_rules, now or datetime.now().time())
            if refused:
                return Decision(DENY, refused)  # denied events keep no links (ERD rule)
            if spot_check_rate > 0 and (rng or random).random() < spot_check_rate:
                return Decision(INSPECT, REASON_SPOT, **links)
            if lot:
                return Decision(ALLOW, f"{REASON_PERMIT} - park in {lot}", lot=lot, **links)
            return Decision(ALLOW, REASON_PERMIT, **links)
        # 4. Revoked: denied events keep no links (ERD rule).
        if permit.status == "revoked":
            return Decision(DENY, REASON_REVOKED)
        # 5. Suspended.
        if permit.status == "suspended":
            return Decision(INSPECT, REASON_SUSPENDED, **links)
        # 6. Past its end date.
        if permit.valid_until < today:
            return Decision(INSPECT, REASON_EXPIRED, **links)
        # Not in the prompt's table: an active permit that starts in the future.
        return Decision(DENY, REASON_NOT_YET)

    # 7. Not registered, but one character away from exactly one registered plate.
    if vehicle is None:
        close = near_match(plate, lookups.known_plates)
        if close:
            return Decision(REVIEW, f"No clear match - possible plate {close}")
        # Only a piece of one or more registered plates (cut off in the photo).
        whole = partial_matches(plate, lookups.known_plates)
        if whole:
            hint = f" - possible plate {whole[0]}" if len(whole) == 1 else ""
            return Decision(REVIEW, REASON_PARTIAL + hint)

    # 8. Nothing matches (or a registered vehicle with no permit at all).
    return Decision(DENY, REASON_NOT_FOUND)
