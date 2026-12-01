from threading import RLock

from codedrift.updates.manifest_editor import (
    get_available_updates,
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
            "updates": updates,
            "update_batch": record.get("update_batch"),
        }

    def approve_updates(self, scan_id, update_ids):

        with self.lock:

            record = self.get_completed_scan(scan_id)

            existing = record.get("update_batch")

            if existing and existing["status"] != "closed":
                raise UpdateError(
                    "An update batch already exists. "
                    "Check its status before continuing."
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

            writer = GitHubWriter(
                record["repository_url"]
            )

            batch = writer.apply_updates(selected)

            batch["created_at"] = utc_now()
            batch["rescan_id"] = None

            self.store.update(
                scan_id,
                update_batch=batch,
            )

            return batch

    def refresh_status(self, scan_id):

        with self.lock:

            record = self.get_completed_scan(scan_id)

            batch = record.get("update_batch")

            if not batch:
                raise UpdateError("No update batch exists.")

            writer = GitHubWriter(
                record["repository_url"]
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