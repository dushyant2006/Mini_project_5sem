import os

from fastapi import HTTPException

from codedrift.api.github_oauth import (
    require_user,
    ORIGIN,
)

from codedrift.updates.github_app_auth import GitHubAppAuth
from codedrift.updates.manifest_editor import UpdateError


def multi_user_enabled():
    return os.getenv("CODEDRIFT_MULTI_USER") == "1"


def get_user_id(request):
    session = require_user(request)
    return session["user"]["id"]


def verify_request_origin(request):
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(
            status_code=403,
            detail="Invalid request origin.",
        )


def verify_scan_owner(store, scan_id, request):
    user_id = get_user_id(request)
    record = store.get(scan_id)

    if not record or record.get("owner_id") != user_id:
        raise HTTPException(
            status_code=404,
            detail="Scan not found.",
        )

    return record


def get_user_repository_access(request, repository_url):
    session = require_user(request)

    auth = GitHubAppAuth()

    result = auth.get_repository_access(repository_url)

    if not result.get("authorized"):
        return result

    repository = auth.repository_name(repository_url)

    try:
        details = auth.request(
            "GET",
            f"/repos/{repository}",
            session["access_token"],
        )

        permissions = details.get("permissions", {})

        allowed = (
            details.get("full_name", "").lower()
            == repository.lower()
            and details.get("private") is False
            and not details.get("archived")
            and not details.get("disabled")
            and permissions.get("push") is True
        )

        if not allowed:
            result.update({
                "authorized": False,
                "mode": "read_only",
                "status": "user_permission_denied",
                "message": (
                    "Your GitHub account does not have "
                    "the required repository write permissions."
                ),
            })

    except UpdateError:
        result.update({
            "authorized": False,
            "mode": "read_only",
            "status": "user_permission_unverified",
            "message": (
                "Unable to verify your GitHub permissions. "
                "Check the App installation or sign in again."
            ),
        })

    return result


def require_repository_write_access(
    request,
    repository_url,
):
    access = get_user_repository_access(
        request,
        repository_url,
    )

    if not access.get("authorized"):
        raise HTTPException(
            status_code=403,
            detail=access["message"],
        )

    return access
