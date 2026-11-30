"""Only an active admin may run gate checks. Checked on the server, every request."""

from fastapi import Depends, Header, HTTPException, Request

from .db import Database


def get_db(request: Request) -> Database:
    db = getattr(request.app.state, "db", None)
    if db is None:
        from .settings import get_settings

        problem = get_settings().key_problem or "not connected"
        raise HTTPException(503, f"The service is not connected to Supabase ({problem}). Fix python/.env and restart it.")
    return db


async def require_admin(authorization: str | None = Header(default=None), db: Database = Depends(get_db)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in first: the request has no access token.")
    token = authorization.split(" ", 1)[1].strip()
    user_id = await db.user_id_for_token(token)
    if not user_id:
        raise HTTPException(401, "The access token is not valid or has expired. Sign in again.")
    profile = await db.profile(user_id)
    if not profile or not profile.get("is_active") or profile.get("role") != "admin":
        raise HTTPException(403, "Only an active admin can run gate checks.")
    return user_id
