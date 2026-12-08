"""Sign-in and role checks. Done on the server for every request.

401 = no valid sign-in. 403 = signed in, but the role (or an inactive account)
does not allow the action.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request

from .db import Database

ROLES = ("admin", "security", "staff")


def get_db(request: Request) -> Database:
    db = getattr(request.app.state, "db", None)
    if db is None:
        from .settings import get_settings

        problem = get_settings().key_problem or "not connected"
        raise HTTPException(503, f"The service is not connected to Supabase ({problem}). Fix python/.env and restart it.")
    return db


@dataclass(frozen=True)
class Staff:
    user_id: str
    role: str
    token: str  # the user's own access token, passed on so row-level security applies


async def current_staff(
    request: Request,
    authorization: str | None = Header(default=None),
    db: Database = Depends(get_db),
) -> Staff:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in first: the request has no access token.")
    token = authorization.split(" ", 1)[1].strip()
    user_id = await db.user_id_for_token(token)
    if not user_id:
        raise HTTPException(401, "The access token is not valid or has expired. Sign in again.")
    profile = await db.profile(user_id)
    if not profile or not profile.get("is_active"):
        raise HTTPException(403, "This account has no active staff access.")
    staff = Staff(user_id=user_id, role=profile["role"], token=token)
    request.state.user_id = user_id  # for the request log (an ID only, no email)
    return staff


def require_role(*roles: str):
    """A dependency that lets only the given roles through."""

    async def check(staff: Staff = Depends(current_staff)) -> Staff:
        if staff.role not in roles:
            allowed = " or ".join(roles)
            raise HTTPException(403, f"Only {allowed} accounts can do this.")
        return staff

    return check


async def require_admin(staff: Staff = Depends(require_role("admin"))) -> str:
    """Gate checks: admin only (kept for /check-plate and /check-permission)."""
    return staff.user_id
