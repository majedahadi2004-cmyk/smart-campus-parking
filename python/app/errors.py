"""One error format for every endpoint, and a request log without personal data.

Every error answer looks like:
    {"detail": "plain message",
     "error": {"status": 400, "code": "validation_failed", "message": "...",
               "fields": {"plate_number": "..."}, "request_id": "a1b2c3d4"}}
"detail" stays for the Gate tab, which already reads it.
"""

from __future__ import annotations

import logging
import time
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("api")

CODES = {
    400: "bad_request",
    401: "not_signed_in",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    413: "too_large",
    422: "validation_failed",
    502: "database_error",
    503: "unavailable",
}


def setup_logging(log_file: str) -> None:
    if log.handlers:
        return
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    log.addHandler(console)
    if log_file:
        path = Path(log_file)
        if not path.is_absolute():
            path = Path(__file__).resolve().parent.parent / path
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(fmt)
        log.addHandler(handler)


def body(request: Request, status: int, message: str, fields: dict | None = None) -> JSONResponse:
    error = {
        "status": status,
        "code": CODES.get(status, "error"),
        "message": message,
        "request_id": getattr(request.state, "request_id", None),
    }
    if fields:
        error["fields"] = fields
    return JSONResponse({"detail": message, "error": error}, status_code=status)


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_log(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex[:8]
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:  # unexpected: log the type only, answer with a plain 500
            log.exception("id=%s %s %s crashed", request.state.request_id, request.method, request.url.path)
            response = body(request, 500, "Something went wrong on the server. The error was logged.")
        millis = int((time.perf_counter() - started) * 1000)
        user = getattr(request.state, "user_id", None)
        # Path only (no query string), user ID only (no email, no token), no request body.
        log.info(
            "id=%s %s %s -> %s %dms user=%s",
            request.state.request_id, request.method, request.url.path, response.status_code, millis, user[:8] if user else "-",
        )
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        response = body(request, error.status_code, str(error.detail))
        if error.status_code == 401:
            response.headers["WWW-Authenticate"] = "Bearer"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        fields = {}
        for item in error.errors():
            name = ".".join(str(part) for part in item["loc"] if part not in ("body", "query", "path"))
            message = str(item.get("msg", "Invalid value"))
            fields[name or "body"] = message.removeprefix("Value error, ")
        # 400 rather than FastAPI's default 422: the brief's convention for bad input.
        name, message = next(iter(fields.items()))
        return body(request, 400, message if name == "body" else f"{name}: {message}", fields)
