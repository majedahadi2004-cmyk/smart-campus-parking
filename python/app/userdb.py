"""Database access for the /api routes, as the signed-in user.

Every request carries the user's own access token and the public key, the same
way the web app's Supabase client does. So two checks guard each change:
the role check in api.py, and the database's row-level security policies.
All values go to PostgREST as query parameters or JSON bodies, never pasted
into SQL text, so they cannot change the query (parameterized by design).
"""

from __future__ import annotations

from typing import Any

import logging

import httpx
from fastapi import HTTPException

log = logging.getLogger("api")

# PostgreSQL / PostgREST error codes → (HTTP status, plain message)
PG_ERRORS = {
    "23505": (409, "That record already exists."),
    "23503": (409, "A record this one points to does not exist."),
    "23514": (400, "A value is outside what the database allows."),
    "23502": (400, "A required value is missing."),
    "22P02": (400, "A value has the wrong format."),
    "22001": (400, "A value is too long."),
    "42501": (403, "Your role is not allowed to do this."),
    "P0002": (404, "The record was not found."),
    "PGRST116": (404, "The record was not found."),
    "PGRST205": (503, "This part of the database is not set up yet. Run its script in database/ first."),
}


class UserDB:
    def __init__(self, base_url: str, publishable_key: str, token: str, client: httpx.AsyncClient):
        self.rest = f"{base_url.rstrip('/')}/rest/v1"
        self.headers = {"apikey": publishable_key, "Authorization": f"Bearer {token}"}
        self.client = client

    async def _send(
        self, method: str, path: str, *, params: dict | None = None, json: Any = None,
        prefer: str | None = None, messages: dict | None = None,
    ) -> Any:
        headers = dict(self.headers)
        if prefer:
            headers["Prefer"] = prefer
        try:
            response = await self.client.request(method, f"{self.rest}/{path}", params=params, json=json, headers=headers)
        except httpx.HTTPError as error:
            raise HTTPException(502, "The database could not be reached. Try again in a moment.") from error
        if response.status_code >= 400:
            raise translate(response, messages)
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    async def select(self, table: str, params: dict) -> list[dict]:
        return await self._send("GET", table, params=params)

    async def insert(self, table: str, row: dict, select: str = "*", messages: dict | None = None) -> dict:
        rows = await self._send(
            "POST", table, params={"select": select}, json=row, prefer="return=representation", messages=messages
        )
        return rows[0]

    async def update(self, table: str, match: dict, changes: dict, select: str = "*") -> list[dict]:
        params = {**match, "select": select}
        return await self._send("PATCH", table, params=params, json=changes, prefer="return=representation")

    async def rpc(self, function: str, args: dict) -> Any:
        return await self._send("POST", f"rpc/{function}", json=args)


def translate(response: httpx.Response, messages: dict | None = None) -> HTTPException:
    """A database error as an HTTP error the caller can act on (no SQL details)."""
    try:
        body = response.json()
    except ValueError:
        body = {}
    code = str(body.get("code") or "")
    if code in PG_ERRORS:
        status, message = PG_ERRORS[code]
        if messages and code in messages:
            return HTTPException(status, messages[code])
        # Messages raised on purpose by our own functions are already plain language.
        if code in ("42501", "P0002", "22001") and body.get("message") and "row-level security" not in body["message"]:
            message = body["message"]
        return HTTPException(status, message)
    if response.status_code in (401, 403):
        return HTTPException(403, "Your role is not allowed to do this.")
    # Unexpected: log the database's error code only (its message can contain values).
    log.warning("database error HTTP %s code=%s", response.status_code, code or "-")
    return HTTPException(502, "The database rejected the request.")
