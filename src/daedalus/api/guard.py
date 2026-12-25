"""Item 118: read-only mode and a shared password, both off unless set in the environment.

DAEDALUS_READ_ONLY=1   only viewing and calculating; nothing is saved or started.
DAEDALUS_PASSWORD=...  the browser asks for it (any user name). Use HTTPS in front when the app
                       is reachable from outside this computer.
"""

from __future__ import annotations

import base64
import binascii
import os
import secrets
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse

# POSTs that only calculate. Anything not listed is refused in read-only mode.
COMPUTE_ONLY = (
    "/v1/analysis/beam",
    "/v1/analysis/design-comparison",
    "/v1/analysis/race-breakdown",
    "/v1/analysis/racing-points",
    "/v1/analysis/test-plan",
    "/v1/blackbox/",
    "/v1/f1/compare",
    "/v1/forge/measure",
    "/v1/forge/pass-probability",
    "/v1/lab/",  # the lab route itself refuses to save in read-only mode
    "/v1/oracle/points",
    "/v1/race/",
)


def writes(method: str, path: str) -> bool:
    if method in ("GET", "HEAD", "OPTIONS"):
        return False
    path = path.removeprefix("/api")  # the built cockpit calls /api/v1/...
    return not any(path == p or (p.endswith("/") and path.startswith(p)) for p in COMPUTE_ONLY)


def password_ok(header: str, password: str) -> bool:
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        given = base64.b64decode(encoded, validate=True).partition(b":")[2]
    except binascii.Error:
        return False
    return secrets.compare_digest(given, password.encode())


async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    password = os.environ.get("DAEDALUS_PASSWORD")
    if password and not password_ok(request.headers.get("authorization", ""), password):
        return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Daedalus X"'})
    if os.environ.get("DAEDALUS_READ_ONLY") and writes(request.method, request.url.path):
        note = "This copy is read-only. Run the app on your computer to save or start things."
        return JSONResponse({"detail": note}, status_code=403)
    return await call_next(request)
