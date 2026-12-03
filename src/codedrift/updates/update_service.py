from threading import RLock
from codedrift.security.osv_client import scan_dependency
from codedrift.updates.github_app_auth import GitHubAppAuth

from codedrift.updates.manifest_editor import (
    get_available_updates,
    get_unsupported_updates,
    UpdateError,
)

from codedrift.updates.github_writer import GitHubWriter
from codedrift.api.scan_store import utc_now


class UpdateService:

    def __init__(self, store):

        self.store = store
        self.lock = RLock()

    def get_completed_scan(self, scan_id):

        record = self.store.get(scan_id)

        if record is None:
            raise UpdateError("Scan not found.")

        if record["status"] != "completed":
            raise UpdateError("Scan is not completed.")

        return record

    def get_updates(self, scan_id):

        record = self.get_completed_scan(scan_id)

        updates = get_available_updates(
            record["report"]
        )

        return {
            "scan_id": str(scan_id),
            "total_available": record["report"].get(
                "updates_found", 0
            ),
            "supported_updates": len(updates),
            "unsupported_updates": get_unsupported_updates(record["report"]),
            "updates": updates,
            "update_batch": record.get("update_batch"),
        }

    def approve_updates(self, scan_id, update_ids, user_token=None):

        with self.lock:

            record = self.get_completed_scan(scan_id)

            existing = record.get("update_batch")

            if existing and existing["status"] != "closed":
                raise UpdateError(
                    "An update batch already exists. "
                    "Check its status before continuing."
                )

            repository = GitHubAppAuth().repository_name(
                record["repository_url"]
            ).lower()

            for other in self.store.list_scans():

                if str(other["id"]) == str(scan_id):
                    continue

                other_batch = other.get("update_batch")

                if not other_batch:
                    continue

                other_repository = GitHubAppAuth().repository_name(
                    other["repository_url"]
                ).lower()

                if (
                    repository == other_repository
                    and other_batch.get("status") in {
                        "pending_merge",
                        "creating",
                        "creation_unverified",
                    }
                ):
                    raise UpdateError(
                        "An active update batch already exists for "
                        "this repository. Check the previous scan."
                    )

            available = get_available_updates(
                record["report"]
            )

            mapping = {
                item["id"]: item
                for item in available
            }

            ids = list(dict.fromkeys(update_ids))

            if not ids:
                raise UpdateError("Select at least one update.")

            if any(item not in mapping for item in ids):
                raise UpdateError("Invalid update selection.")

            selected = [
                mapping[item]
                for item in ids
            ]

            if user_token is not None:
                writer = GitHubWriter(
                    record["repository_url"],
                    user_token=user_token,
                )
            else:
                writer = GitHubWriter(
                    record["repository_url"]
                )

            for item in selected:

                security = scan_dependency({
                    "name": item["name"],
                    "ecosystem": item["ecosystem"],
                    "baseline_version": item["new_version"],
                })

                if security.get("security_status") != "no_known_vulnerabilities":
                    raise UpdateError(
                        "Candidate security verification failed for "
                        + item["name"]
                    )

            self.store.update(
                scan_id,
                update_batch={
                    "status": "creating",
                    "repository": repository,
                    "updates": selected,
                    "updates_count": len(selected),
                    "created_at": utc_now(),
                    "rescan_id": None,
                },
            )

            try:
                batch = writer.apply_updates(selected)

            except Exception:
                self.store.update(
                    scan_id,
                    update_batch={
                        "status": "creation_unverified",
                        "repository": repository,
                        "updates": selected,
                        "updates_count": len(selected),
                        "created_at": utc_now(),
                        "rescan_id": None,
                        "error": (
                            "Check GitHub for an existing pull request "
                            "or branch before retrying."
                        ),
                    },
                )
                raise

            batch["created_at"] = utc_now()
            batch["rescan_id"] = None

            self.store.update(
                scan_id,
                update_batch=batch,
            )

            return batch

    def refresh_status(self, scan_id, user_token=None):

        with self.lock:

            record = self.get_completed_scan(scan_id)

            batch = record.get("update_batch")

            if not batch:
                raise UpdateError("No update batch exists.")

            if user_token is not None:
                writer = GitHubWriter(
                    record["repository_url"],
                    user_token=user_token,
                )
            else:
                writer = GitHubWriter(
                    record["repository_url"]
                )

            if not batch.get("pull_request_number"):
                raise UpdateError(
                    "Pull request creation is unverified. "
                    "Administrator reconciliation is required."
                )

            pull_request = writer.get_pull_request(
                batch["pull_request_number"]
            )

            if pull_request.get("merged"):
                batch["status"] = "merged"
                batch["merged_at"] = pull_request.get(
                    "merged_at"
                )

            elif pull_request.get("state") == "closed":
                batch["status"] = "closed"

            else:
                batch["status"] = "pending_merge"

            batch["last_checked_at"] = utc_now()

            self.store.update(
                scan_id,
                update_batch=batch,
            )

            return batch