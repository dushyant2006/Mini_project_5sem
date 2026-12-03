import pytest

from codedrift.updates.manifest_editor import (
    update_requirement,
    get_available_updates,
    UpdateError,
)
from codedrift.updates.update_service import UpdateService
from codedrift.api.scan_store import ScanStore


def test_update_requirement():
    result = update_requirement(
        "flask==2.3.2\nrequests==2.31.0\n",
        "flask", "2.3.2", "3.1.3"
    )
    assert result == "flask==3.1.3\nrequests==2.31.0\n"


def test_preserve_comment():
    result = update_requirement(
        "Flask==2.3.2  # Web framework\n",
        "flask", "2.3.2", "3.1.3"
    )
    assert result == "Flask==3.1.3  # Web framework\n"


def test_reject_changed_baseline():
    with pytest.raises(UpdateError):
        update_requirement(
            "flask==3.0.0\n",
            "flask", "2.3.2", "3.1.3"
        )


def test_reject_downgrade():
    with pytest.raises(UpdateError):
        update_requirement(
            "flask==3.1.3\n",
            "flask", "3.1.3", "2.3.2"
        )


def test_reject_duplicate():
    with pytest.raises(UpdateError):
        update_requirement(
            "flask==2.3.2\nflask==2.3.2\n",
            "flask", "2.3.2", "3.1.3"
        )


def test_reject_missing_package():
    with pytest.raises(UpdateError):
        update_requirement(
            "requests==2.31.0\n",
            "flask", "2.3.2", "3.1.3"
        )


def sample_report():
    return {
        "updates_found": 1,
        "dependencies": [
            {
                "name": "flask",
                "ecosystem": "pypi",
                "source": "requirements.txt",
                "constraint": "==2.3.2",
                "baseline_version": "2.3.2",
                "latest_release": "3.1.3",
                "comparison_status": "update_available",
                "candidate_security_status": "no_known_vulnerabilities",
            }
        ],
    }


def test_available_updates():
    result = get_available_updates(sample_report())
    assert len(result) == 1
    assert result[0]["name"] == "flask"
    assert result[0]["new_version"] == "3.1.3"


def test_unsupported_manifest():
    report = sample_report()
    report["dependencies"][0]["source"] = "pyproject.toml"
    assert get_available_updates(report) == []


def create_completed_scan(tmp_path):
    store = ScanStore(tmp_path)
    record = store.create(
        "https://github.com/example/demo.git"
    )
    store.update(
        record["id"],
        status="completed",
        report=sample_report(),
    )
    return store, record["id"]


def test_update_service(tmp_path):
    store, scan_id = create_completed_scan(tmp_path)
    service = UpdateService(store)
    result = service.get_updates(scan_id)
    assert result["total_available"] == 1
    assert result["supported_updates"] == 1


def test_invalid_selection(tmp_path):
    store, scan_id = create_completed_scan(tmp_path)
    service = UpdateService(store)

    with pytest.raises(UpdateError):
        service.approve_updates(scan_id, [999])


def test_approval_and_merge(tmp_path, monkeypatch):
    store, scan_id = create_completed_scan(tmp_path)

    class FakeWriter:

        def __init__(self, url):
            pass

        def apply_updates(self, updates):
            return {
                "status": "pending_merge",
                "pull_request_number": 1,
                "updates_count": len(updates),
                "updates": updates,
            }

        def get_pull_request(self, number):
            return {
                "merged": True,
                "state": "closed",
                "merged_at": "2026-12-01",
            }

    monkeypatch.setattr(
        "codedrift.updates.update_service.GitHubWriter",
        FakeWriter,
    )

    service = UpdateService(store)

    monkeypatch.setattr(
        "codedrift.updates.update_service.scan_dependency",
        lambda dependency: {
            "security_status": "no_known_vulnerabilities"
        },
    )

    batch = service.approve_updates(scan_id, [0])
    assert batch["status"] == "pending_merge"

    result = service.refresh_status(scan_id)
    assert result["status"] == "merged"

    original = store.get(scan_id)
    assert original["report"]["updates_found"] == 1


@pytest.mark.parametrize("status", [
    "vulnerable",
    "lookup_failed",
    "not_checked",
    None,
])
def test_reject_unverified_candidate(status):
    report = sample_report()
    report["dependencies"][0]["candidate_security_status"] = status
    assert get_available_updates(report) == []
