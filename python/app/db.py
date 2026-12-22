"""Supabase access with the service-role key (server only).

Uses Supabase's REST API (PostgREST) and Auth API directly through httpx.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, time, timezone

import httpx

from .rules import Decision, LotRule, Lookups, Permit, Vehicle, VisitorPass, normalize_plate
from .settings import Settings


class DatabaseError(RuntimeError):
    pass


def _clock(value: str) -> time:
    """A Postgres time ("07:00:00"); "24:00:00" becomes time.max."""
    return time.max if value.startswith("24:") else time.fromisoformat(value)


class Database:
    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.base = settings.supabase_url.rstrip("/")
        key = settings.supabase_service_key
        self.headers = {"apikey": key}
        # Legacy service_role keys are JWTs and also go in Authorization.
        # New secret keys (sb_secret_...) only need the apikey header.
        if key.startswith("eyJ"):
            self.headers["Authorization"] = f"Bearer {key}"
        self.client = client

    async def _get(self, path: str, params: dict) -> list[dict]:
        response = await self.client.get(f"{self.base}/rest/v1/{path}", params=params, headers=self.headers)
        if response.status_code >= 400:
            raise DatabaseError(f"{path}: HTTP {response.status_code} {response.text[:300]}")
        return response.json()

    # ----- sign-in -----

    async def user_id_for_token(self, token: str) -> str | None:
        """The Supabase user behind an access token, or None if the token is not valid."""
        response = await self.client.get(
            f"{self.base}/auth/v1/user",
            headers={"apikey": self.headers["apikey"], "Authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            return None
        return response.json().get("id")

    async def profile(self, user_id: str) -> dict | None:
        rows = await self._get("profiles", {"user_id": f"eq.{user_id}", "select": "role,is_active"})
        return rows[0] if rows else None

    # ----- lookups for the rules -----

    async def lookups(self, plate: str, known_plates: list[str] | None = None) -> Lookups:
        """Vehicle, permits and a current visitor pass for the plate. The two
        queries run at the same time. known_plates (if already fetched) feeds
        the one-character-off hint."""
        plate = normalize_plate(plate)
        if not plate:
            return Lookups()
        now = datetime.now(timezone.utc).isoformat()
        vehicles, passes, lot_rules = await asyncio.gather(
            self._get(
                "vehicles",
                {
                    "plate_number": f"eq.{plate}",
                    "select": "id,plate_number,vehicle_permits(id,permit_type,status,valid_from,valid_until)",
                },
            ),
            self._get(
                "visitor_passes",
                {
                    "plate_number": f"eq.{plate}",
                    "valid_from": f"lte.{now}",
                    "valid_until": f"gte.{now}",
                    "select": "id,plate_number,valid_from,valid_until",
                    "order": "valid_until.desc",
                    "limit": "1",
                },
            ),
            self.lot_rules(),
        )
        if vehicles:
            known = []
        elif known_plates is not None:
            known = known_plates
        else:
            known = [row["plate_number"] for row in await self._get("vehicles", {"select": "plate_number"})]

        vehicle = None
        if vehicles:
            row = vehicles[0]
            permits = tuple(
                Permit(
                    id=p["id"],
                    permit_type=p["permit_type"],
                    status=p["status"],
                    valid_from=date.fromisoformat(p["valid_from"]),
                    valid_until=date.fromisoformat(p["valid_until"]),
                )
                for p in row.get("vehicle_permits") or []
            )
            vehicle = Vehicle(id=row["id"], plate_number=row["plate_number"], permits=permits)

        valid_pass = None
        if passes:
            p = passes[0]
            valid_pass = VisitorPass(
                id=p["id"],
                plate_number=p["plate_number"],
                valid_from=datetime.fromisoformat(p["valid_from"]),
                valid_until=datetime.fromisoformat(p["valid_until"]),
            )
        return Lookups(vehicle=vehicle, valid_pass=valid_pass, known_plates=known, lot_rules=lot_rules)

    async def lot_rules(self) -> list[LotRule]:
        """Every row of permit_type_lots for an active lot, with the lot's counts.
        No table yet (permit_type_lots.sql not run): no rules."""
        response = await self.client.get(
            f"{self.base}/rest/v1/permit_type_lots",
            params={"select": "permit_type,allowed_from,allowed_to,parking_lots(name,capacity,occupied_count,is_active)"},
            headers=self.headers,
        )
        if response.status_code == 404:
            return []
        if response.status_code >= 400:
            raise DatabaseError(f"permit_type_lots: HTTP {response.status_code} {response.text[:300]}")
        rules = []
        for row in response.json():
            lot = row.get("parking_lots") or {}
            if not lot or not lot.get("is_active", True):
                continue
            rules.append(LotRule(
                permit_type=row["permit_type"],
                lot_name=lot["name"],
                allowed_from=_clock(row["allowed_from"]),
                allowed_to=_clock(row["allowed_to"]),
                capacity=lot["capacity"],
                occupied=lot["occupied_count"],
            ))
        return rules

    async def known_plates(self) -> list[str]:
        """Every registered plate and every visitor-pass plate valid now."""
        now = datetime.now(timezone.utc).isoformat()
        vehicles, passes = await asyncio.gather(
            self._get("vehicles", {"select": "plate_number"}),
            self._get("visitor_passes", {"select": "plate_number", "valid_from": f"lte.{now}", "valid_until": f"gte.{now}"}),
        )
        return sorted({row["plate_number"] for row in vehicles + passes})

    async def lot_exists(self, lot_id: str) -> bool:
        return bool(await self._get("parking_lots", {"id": f"eq.{lot_id}", "select": "id"}))

    async def lots_by_name(self) -> dict[str, dict]:
        """Every lot as {name: {id, capacity, occupied_count}}."""
        rows = await self._get("parking_lots", {"select": "id,name,capacity,occupied_count"})
        return {row["name"]: row for row in rows}

    async def review_outcome(self, event_id: str) -> str | None:
        """The security officer's decision on a review/inspect gate event: "allow",
        "deny", or None while it is still open."""
        rows = await self._get("security_reviews", {"gate_event_id": f"eq.{event_id}", "select": "final_decision"})
        return rows[0]["final_decision"] if rows else None

    async def gate_event_decision(self, event_id: str) -> str | None:
        """The gate event's own decision ("allow", "deny", "review", "inspect"), None if no such event."""
        rows = await self._get("gate_events", {"id": f"eq.{event_id}", "select": "decision"})
        return rows[0]["decision"] if rows else None

    # ----- saving -----

    async def set_occupancy(self, lot_id: str, occupied: int) -> None:
        response = await self.client.patch(
            f"{self.base}/rest/v1/parking_lots",
            params={"id": f"eq.{lot_id}"},
            headers={**self.headers, "Prefer": "return=minimal"},
            json={"occupied_count": occupied},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"parking_lots: HTTP {response.status_code} {response.text[:300]}")

    async def set_parked_lot(self, event_id: str, lot_id: str) -> None:
        """The lot an allowed car parked in, seen by the model's bay sensors."""
        response = await self.client.patch(
            f"{self.base}/rest/v1/gate_events",
            params={"id": f"eq.{event_id}"},
            headers={**self.headers, "Prefer": "return=minimal"},
            json={"lot_id": lot_id},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"gate_events: HTTP {response.status_code} {response.text[:300]}")

    async def add_sensor_events(self, lot_id: str, event_type: str, count: int) -> None:
        """One sensor_events row per car that came in ("entry") or left ("exit")."""
        if count <= 0:
            return
        response = await self.client.post(
            f"{self.base}/rest/v1/sensor_events",
            headers={**self.headers, "Prefer": "return=minimal"},
            json=[{"lot_id": lot_id, "event_type": event_type} for _ in range(count)],
        )
        if response.status_code >= 400:
            raise DatabaseError(f"sensor_events: HTTP {response.status_code} {response.text[:300]}")

    async def record_gate_check(self, plate: str, lot_id: str | None, confidence: float | None, decision: Decision) -> str:
        """Saves the gate event (and an open review for review/inspect). Returns its ID."""
        response = await self.client.post(
            f"{self.base}/rest/v1/rpc/record_gate_check",
            headers=self.headers,
            json={
                "p_plate_number": plate or "UNREADABLE",
                "p_lot_id": lot_id,
                "p_decision": decision.decision,
                "p_confidence": confidence,
                "p_decision_reason": decision.reason,
                "p_vehicle_id": decision.vehicle_id,
                "p_permit_id": decision.permit_id,
                "p_visitor_pass_id": decision.visitor_pass_id,
            },
        )
        if response.status_code >= 400:
            if "PGRST202" in response.text:
                raise DatabaseError("The record_gate_check function is missing. Run database/record_gate_check.sql in Supabase.")
            raise DatabaseError(f"record_gate_check: HTTP {response.status_code} {response.text[:300]}")
        return response.json()

    async def save_review_photo(self, event_id: str, jpeg: bytes) -> str:
        """Uploads the photo of a review/inspect check to the private gate-photos
        bucket and links it to the gate event. Returns the photo's path."""
        path = f"{event_id}.jpg"
        response = await self.client.post(
            f"{self.base}/storage/v1/object/gate-photos/{path}",
            headers={**self.headers, "Content-Type": "image/jpeg", "x-upsert": "true"},
            content=jpeg,
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo upload: HTTP {response.status_code} {response.text[:300]}")
        response = await self.client.patch(
            f"{self.base}/rest/v1/gate_events",
            params={"id": f"eq.{event_id}"},
            headers={**self.headers, "Prefer": "return=minimal"},
            json={"photo_path": path},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo link: HTTP {response.status_code} {response.text[:300]}")
        return path

    # ----- violation reports -----

    async def vehicle_id_for_plate(self, plate: str) -> str | None:
        rows = await self._get("vehicles", {"plate_number": f"eq.{normalize_plate(plate)}", "select": "id"})
        return rows[0]["id"] if rows else None

    async def save_violation_photo(self, violation_id: str, jpeg: bytes) -> str:
        """Uploads a violation photo to gate-photos/violations/ and links it."""
        path = f"violations/{violation_id}.jpg"
        response = await self.client.post(
            f"{self.base}/storage/v1/object/gate-photos/{path}",
            headers={**self.headers, "Content-Type": "image/jpeg", "x-upsert": "true"},
            content=jpeg,
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo upload: HTTP {response.status_code} {response.text[:300]}")
        response = await self.client.patch(
            f"{self.base}/rest/v1/violations",
            params={"id": f"eq.{violation_id}"},
            headers={**self.headers, "Prefer": "return=minimal"},
            json={"photo_path": path},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo link: HTTP {response.status_code} {response.text[:300]}")
        return path

    async def old_violation_photos(self, before_iso: str) -> list[dict]:
        """Violations with a photo reported before the given time ([] if the table is missing)."""
        response = await self.client.get(
            f"{self.base}/rest/v1/violations",
            params={"select": "id,photo_path", "photo_path": "not.is.null", "occurred_at": f"lt.{before_iso}"},
            headers=self.headers,
        )
        if response.status_code == 404:
            return []
        if response.status_code >= 400:
            raise DatabaseError(f"violations: HTTP {response.status_code} {response.text[:300]}")
        return response.json()

    async def delete_violation_photos(self, ids: list[str], paths: list[str]) -> None:
        response = await self.client.request(
            "DELETE", f"{self.base}/storage/v1/object/gate-photos", headers=self.headers, json={"prefixes": paths}
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo delete: HTTP {response.status_code} {response.text[:300]}")
        response = await self.client.patch(
            f"{self.base}/rest/v1/violations",
            params={"id": f"in.({','.join(ids)})"},
            headers={**self.headers, "Prefer": "return=minimal"},
            json={"photo_path": None},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo unlink: HTTP {response.status_code} {response.text[:300]}")

    # ----- photo retention -----

    async def events_with_photos(self) -> list[dict]:
        return await self._get(
            "gate_events",
            {"photo_path": "not.is.null", "select": "id,photo_path,occurred_at,security_reviews(reviewed_at)"},
        )

    async def remove_unclear_check(self, event_id: str) -> bool:
        """Removes a gate check that a new photo from the Gate tab replaced: only an unclear
        read ("review") nobody has decided yet. An "inspect" case (expired or suspended
        permit, spot check) always stays for security. Returns True if removed."""
        rows = await self._get("gate_events", {"id": f"eq.{event_id}",
                                               "select": "decision,photo_path,security_reviews(final_decision)"})
        if not rows or rows[0]["decision"] != "review":
            return False
        reviews = rows[0].get("security_reviews") or []
        if isinstance(reviews, dict):
            reviews = [reviews]
        if any(review.get("final_decision") for review in reviews):
            return False
        if rows[0].get("photo_path"):
            await self.delete_photos([event_id], [rows[0]["photo_path"]])
        for table, column in (("security_reviews", "gate_event_id"), ("gate_events", "id")):
            response = await self.client.delete(
                f"{self.base}/rest/v1/{table}",
                params={column: f"eq.{event_id}"},
                headers={**self.headers, "Prefer": "return=minimal"},
            )
            if response.status_code >= 400:
                raise DatabaseError(f"{table}: HTTP {response.status_code} {response.text[:300]}")
        return True

    async def delete_photos(self, event_ids: list[str], paths: list[str]) -> None:
        """Deletes the files through the Storage API, then clears photo_path."""
        response = await self.client.request(
            "DELETE",
            f"{self.base}/storage/v1/object/gate-photos",
            headers=self.headers,
            json={"prefixes": paths},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo delete: HTTP {response.status_code} {response.text[:300]}")
        response = await self.client.patch(
            f"{self.base}/rest/v1/gate_events",
            params={"id": f"in.({','.join(event_ids)})"},
            headers={**self.headers, "Prefer": "return=minimal"},
            json={"photo_path": None},
        )
        if response.status_code >= 400:
            raise DatabaseError(f"photo unlink: HTTP {response.status_code} {response.text[:300]}")
