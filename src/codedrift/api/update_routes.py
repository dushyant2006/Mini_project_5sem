from uuid import UUID
from codedrift.api.github_oauth import require_user
import os
import secrets

from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
    Request,
)

from pydantic import BaseModel, Field

from codedrift.api.user_authorization import (
    multi_user_enabled,
    verify_scan_owner,
    verify_request_origin,
    get_user_repository_access,
    require_repository_write_access,
)

from codedrift.updates.update_service import UpdateService
from codedrift.updates.github_app_auth import GitHubAppAuth
from codedrift.updates.manifest_editor import UpdateError


class ApproveRequest(BaseModel):

    update_ids: list[int] = Field(
        min_length=1,
        max_length=100,
    )


def create_update_router(
    store,
    execute_scan,
    submission_lock,
    max_active_scans=2,
):

    router = APIRouter(
        prefix="/api/v2",
        tags=["Dependency Updates"],
    )

    service = UpdateService(store)

    def verify_admin(request):

        expected = os.getenv("CODEDRIFT_ADMIN_TOKEN", "")
        supplied = request.headers.get("X-CodeDrift-Admin", "")

        if (
            not expected
            or len(expected) < 32
            or not secrets.compare_digest(
                supplied.encode("utf-8"),
                expected.encode("utf-8"),
            )
        ):
            raise HTTPException(
                status_code=403,
                detail="Administrator authorization is required.",
            )

    def verify_origin(request):

        if multi_user_enabled():
            verify_request_origin(request)

            if os.getenv("CODEDRIFT_CLOUD_UPDATES") != "1":
                raise HTTPException(
                    status_code=403,
                    detail="Cloud updates are disabled.",
                )

            return

        verify_admin(request)

        if os.getenv("CODEDRIFT_PUBLIC_DEMO") == "1":
            origin = os.getenv("CODEDRIFT_CLOUD_ORIGIN", "").rstrip("/")

            if (
                os.getenv("CODEDRIFT_CLOUD_UPDATES") != "1"
                or not origin.startswith("https://")
                or request.headers.get("origin") != origin
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Cloud update authorization required.",
                )

            return

        allowed = {
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        }

        if request.headers.get("origin") not in allowed:
            raise HTTPException(
                status_code=403,
                detail="Update operations require the local dashboard.",
            )


    @router.get("/scans/{scan_id}/authorization")
    def get_authorization(scan_id: UUID, request: Request):

        if multi_user_enabled():
            record = verify_scan_owner(
                store, scan_id, request
            )

            if os.getenv("CODEDRIFT_CLOUD_UPDATES") != "1":
                raise HTTPException(
                    status_code=403,
                    detail="Cloud updates are disabled.",
                )

            return get_user_repository_access(
                request,
                record["repository_url"],
            )

        if os.getenv("CODEDRIFT_PUBLIC_DEMO") == "1":
            verify_admin(request)

            if os.getenv("CODEDRIFT_CLOUD_UPDATES") != "1":
                raise HTTPException(
                    status_code=403,
                    detail="Cloud updates are disabled.",
                )

        try:
            record = service.get_completed_scan(scan_id)

            return GitHubAppAuth().get_repository_access(
                record["repository_url"]
            )

        except UpdateError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error),
            )

    @router.get("/scans/{scan_id}/updates")
    def get_updates(scan_id: UUID):

        try:
            return service.get_updates(scan_id)

        except UpdateError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error),
            )

    @router.post("/scans/{scan_id}/updates/approve")
    def approve_updates(
        scan_id: UUID,
        body: ApproveRequest,
        request: Request,
    ):

        verify_origin(request)

        if multi_user_enabled():
            record = verify_scan_owner(
                store, scan_id, request
            )

            require_repository_write_access(
                request,
                record["repository_url"],
            )

        try:
            if multi_user_enabled():
                return service.approve_updates(
                    scan_id,
                    body.update_ids,
                    user_token=require_user(request)["access_token"],
                )

            return service.approve_updates(
                scan_id,
                body.update_ids,
            )

        except UpdateError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error),
            )

    @router.post("/scans/{scan_id}/updates/refresh")
    def refresh_updates(
        scan_id: UUID,
        request: Request,
        background_tasks: BackgroundTasks,
    ):

        verify_origin(request)

        if multi_user_enabled():
            record = verify_scan_owner(
                store, scan_id, request
            )

            require_repository_write_access(
                request,
                record["repository_url"],
            )

        try:

            with service.lock:

                if multi_user_enabled():
                    batch = service.refresh_status(
                        scan_id,
                        user_token=require_user(request)["access_token"],
                    )
                else:
                    batch = service.refresh_status(scan_id)

                if (
                    batch["status"] == "merged"
                    and not batch.get("rescan_id")
                ):

                    with submission_lock:

                        active = sum(
                            item["status"] in {
                                "queued", "running"
                            }
                            for item in store.list_scans()
                        )

                        if active >= max_active_scans:
                            raise HTTPException(
                                status_code=429,
                                detail="Scan limit reached. Try again.",
                            )

                        original = store.get(scan_id)

                        if multi_user_enabled():
                            if (
                                os.getenv("CODEDRIFT_PRESENTATION_MODE") != "1"
                                and len(store.list_scans()) >= 50
                            ):
                                raise HTTPException(
                                    status_code=429,
                                    detail="Scan storage limit reached.",
                                )

                        new_scan = store.create(
                            repository_url=original[
                                "repository_url"
                            ],
                            offline=False,
                            owner_id=original.get("owner_id"),
                            max_comparisons=original[
                                "max_comparisons"
                            ],
                        )

                        batch["rescan_id"] = new_scan["id"]

                        store.update(
                            scan_id,
                            update_batch=batch,
                        )

                        background_tasks.add_task(
                            execute_scan,
                            store,
                            new_scan["id"],
                        )

                return batch

        except UpdateError as error:

            raise HTTPException(
                status_code=400,
                detail=str(error),
            )

    return router