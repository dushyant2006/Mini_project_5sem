import os
import re
import time
from collections import deque
from pathlib import Path
from threading import Lock

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

os.environ["CODEDRIFT_PUBLIC_DEMO"] = "1"
os.environ["CODEDRIFT_LOCAL_AI"] = "0"
os.environ["CODEDRIFT_ENABLE_LOCAL_NPM"] = "0"

from codedrift.api.v2_server import app
from codedrift.api.github_oauth import get_session
from codedrift.api.user_authorization import (
    multi_user_enabled,
    ORIGIN,
)

ROOT = Path(__file__).resolve().parents[3]
DIST = ROOT / "frontend" / "dist"

if not (DIST / "index.html").is_file():
    raise RuntimeError("Frontend production build not found.")

limits = {
    "scan": int(os.getenv("CODEDRIFT_DAILY_SCANS", "10")),
    "ai": int(os.getenv("CODEDRIFT_DAILY_AI", "30")),
}

events = {"scan": deque(), "ai": deque()}
lock = Lock()


def presentation_mode():
    return os.getenv("CODEDRIFT_PRESENTATION_MODE") == "1"


def reserve(kind):
    if presentation_mode():
        return True

    with lock:
        now = time.monotonic()
        queue = events[kind]

        while queue and now - queue[0] >= 86400:
            queue.popleft()

        if len(queue) >= limits[kind]:
            return False

        queue.append(now)
        return True


def reject(status, message):
    return JSONResponse(
        status_code=status,
        content={"detail": message},
    )


@app.middleware("http")
async def production_guard(request: Request, call_next):
    path = request.url.path.rstrip("/")
    method = request.method

    protected = (
        path == "/api/v2/analyze"
        or path == "/api/v2/scans"
        or path.startswith("/api/v2/scans/")
    )

    if multi_user_enabled() and protected:

        session = get_session(request)

        if not session:
            return reject(
                401,
                "Sign in with GitHub first."
            )

        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            if request.headers.get("origin") != ORIGIN:
                return reject(
                    403,
                    "Invalid request origin."
                )


    if method == "DELETE" and path.startswith("/api/"):
        return reject(403, "Deletion is disabled in the public demo.")

    if (
        method == "POST"
        and path.endswith("/cancel")
        and not (
            multi_user_enabled()
            and re.fullmatch(
                r"/api/v2/scans/[^/]+/cancel", path
            )
        )
    ):
        return reject(403, "This operation is disabled in the public demo.")

    if method == "POST" and path == "/api/v2/analyze":
        if (
            not presentation_mode()
            and len(app.state.scan_store.list_scans()) >= 50
        ):
            return reject(429, "Demo scan storage limit reached.")

        if not reserve("scan"):
            return reject(429, "Daily demo scan limit reached.")

    if method == "POST" and re.fullmatch(
        r"/api/v2/scans/[^/]+/ai-remediation/[0-9]+",
        path,
    ):
        token = os.getenv("CODEDRIFT_ADMIN_TOKEN", "")

        if len(token) < 32:
            return reject(503, "AI service is not configured.")

        if not reserve("ai"):
            return reject(429, "Daily AI usage limit reached.")

        headers = [
            (key, value)
            for key, value in request.scope["headers"]
            if key.lower() != b"x-codedrift-admin"
        ]

        headers.append(
            (b"x-codedrift-admin", token.encode("utf-8"))
        )

        request.scope["headers"] = headers

    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"

    return response


app.router.routes[:] = [
    route for route in app.router.routes
    if getattr(route, "path", None) != "/"
]

app.mount(
    "/assets",
    StaticFiles(directory=DIST / "assets"),
    name="frontend-assets",
)


@app.get("/", include_in_schema=False)
@app.get("/app", include_in_schema=False)
@app.get("/app/{path:path}", include_in_schema=False)
def frontend(path: str = ""):
    return FileResponse(DIST / "index.html")
