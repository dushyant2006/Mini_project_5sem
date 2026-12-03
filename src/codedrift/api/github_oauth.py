import os
import json
import time
import secrets
import hashlib
import base64

from threading import RLock
from urllib.parse import urlencode
from urllib.request import Request as URLRequest
from urllib.request import build_opener, HTTPRedirectHandler

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse


router = APIRouter(prefix="/api/v2/auth", tags=["Authentication"])

ORIGIN = "https://codedrift-k86r.onrender.com"
CALLBACK_URL = ORIGIN + "/api/v2/auth/github/callback"

SESSION_COOKIE = "codedrift_session"
STATE_COOKIE = "codedrift_oauth_state"

SESSION_TTL = 3600
STATE_TTL = 600

sessions = {}
pending_states = {}

lock = RLock()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = build_opener(NoRedirect())


def get_config():
    client_id = os.getenv("CODEDRIFT_GITHUB_CLIENT_ID")
    client_secret = os.getenv("CODEDRIFT_GITHUB_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise HTTPException(
            status_code=503,
            detail="GitHub login is not configured."
        )

    return client_id, client_secret


def cleanup():
    now = time.time()

    for store in (sessions, pending_states):
        expired = [
            key for key, value in store.items()
            if value["expires_at"] <= now
        ]

        for key in expired:
            store.pop(key, None)


def github_request(url, token=None, data=None):
    headers = {
        "Accept": "application/json",
        "User-Agent": "CodeDrift-Guard"
    }

    if token:
        headers["Authorization"] = f"Bearer {token}"

    if data is not None:
        headers["Content-Type"] = (
            "application/x-www-form-urlencoded"
        )
        data = urlencode(data).encode("utf-8")

    request = URLRequest(
        url,
        data=data,
        headers=headers
    )

    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(1000001)

            if len(raw) > 1000000:
                raise ValueError("Response too large")

            return json.loads(raw)

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="GitHub authentication request failed."
        )


def get_session(request: Request):
    session_id = request.cookies.get(SESSION_COOKIE)

    with lock:
        cleanup()
        return sessions.get(session_id)


def require_user(request: Request):
    session = get_session(request)

    if not session:
        raise HTTPException(
            status_code=401,
            detail="Sign in with GitHub first."
        )

    return session


@router.get("/github/login")
def github_login():
    client_id, _ = get_config()

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)

    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).decode().rstrip("=")

    with lock:
        cleanup()

        if len(pending_states) >= 500:
            raise HTTPException(
                status_code=429,
                detail="Too many pending login requests."
            )

        pending_states[state] = {
            "verifier": verifier,
            "expires_at": time.time() + STATE_TTL
        }

    params = urlencode({
        "client_id": client_id,
        "redirect_uri": CALLBACK_URL,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256"
    })

    response = RedirectResponse(
        "https://github.com/login/oauth/authorize?" + params,
        status_code=302
    )

    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=STATE_TTL,
        httponly=True,
        secure=True,
        samesite="lax"
    )

    response.headers["Cache-Control"] = "no-store"

    return response


@router.get("/github/callback")
def github_callback(
    request: Request,
    code: str = "",
    state: str = ""
):
    client_id, client_secret = get_config()

    cookie_state = request.cookies.get(STATE_COOKIE, "")

    if (
        not code
        or not state
        or not secrets.compare_digest(
            state.encode(), cookie_state.encode()
        )
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid OAuth authorization state."
        )

    with lock:
        cleanup()
        pending = pending_states.pop(state, None)

    if not pending:
        raise HTTPException(
            status_code=400,
            detail="Login request expired or already used."
        )

    token_data = github_request(
        "https://github.com/login/oauth/access_token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": CALLBACK_URL,
            "code_verifier": pending["verifier"]
        }
    )

    access_token = token_data.get("access_token")

    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="GitHub authorization failed."
        )

    user = github_request(
        "https://api.github.com/user",
        token=access_token
    )

    if not user.get("id") or not user.get("login"):
        raise HTTPException(
            status_code=401,
            detail="GitHub identity verification failed."
        )

    session_id = secrets.token_urlsafe(48)

    ttl = min(
        SESSION_TTL,
        int(token_data.get("expires_in") or SESSION_TTL)
    )

    with lock:
        cleanup()

        old_session = request.cookies.get(SESSION_COOKIE)
        sessions.pop(old_session, None)

        if len(sessions) >= 500:
            raise HTTPException(
                status_code=503,
                detail="Session capacity reached."
            )

        sessions[session_id] = {
            "user": {
                "id": user["id"],
                "login": user["login"],
                "name": user.get("name"),
                "avatar_url": user.get("avatar_url")
            },
            "access_token": access_token,
            "expires_at": time.time() + ttl
        }

    response = RedirectResponse(
        ORIGIN + "/app",
        status_code=303
    )

    response.delete_cookie(
        STATE_COOKIE,
        secure=True,
        httponly=True,
        samesite="lax"
    )

    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=ttl,
        httponly=True,
        secure=True,
        samesite="lax"
    )

    response.headers["Cache-Control"] = "no-store"

    return response


@router.get("/me")
def current_user(request: Request):
    session = get_session(request)

    return JSONResponse(
        {
            "multi_user": os.getenv("CODEDRIFT_MULTI_USER") == "1",
            "authenticated": session is not None,
            "user": session["user"] if session else None
        },
        headers={"Cache-Control": "no-store"}
    )


@router.post("/logout")
def logout(request: Request):
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(
            status_code=403,
            detail="Invalid request origin."
        )

    session_id = request.cookies.get(SESSION_COOKIE)

    with lock:
        sessions.pop(session_id, None)

    response = JSONResponse(
        {"authenticated": False},
        headers={"Cache-Control": "no-store"}
    )

    response.delete_cookie(
        SESSION_COOKIE,
        secure=True,
        httponly=True,
        samesite="lax"
    )

    return response
