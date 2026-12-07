from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
    Request,
)

from pydantic import BaseModel, Field

from codedrift.updates.update_service import UpdateService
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

    def verify_origin(request):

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

        try:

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

        try:

            with service.lock:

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

                        new_scan = store.create(
                            repository_url=original[
                                "repository_url"
                            ],
                            offline=False,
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