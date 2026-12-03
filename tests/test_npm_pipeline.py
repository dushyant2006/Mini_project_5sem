import json
import pytest

from codedrift.updates.npm_pipeline import prepare_npm_update
from codedrift.updates.manifest_editor import UpdateError


def sample_data():
    manifest = {
        "dependencies": {
            "yaml": "2.8.2"
        }
    }

    lockfile = {
        "lockfileVersion": 3,
        "packages": {
            "": {
                "dependencies": {
                    "yaml": "2.8.2"
                }
            },
            "node_modules/yaml": {
                "version": "2.8.2"
            }
        }
    }

    updates = [{
        "name": "yaml",
        "group": "runtime",
        "constraint": "2.8.2",
        "old_version": "2.8.2",
        "new_version": "2.8.3",
    }]

    return manifest, lockfile, updates


def test_prepare_npm_update(monkeypatch):
    manifest, lockfile, updates = sample_data()

    def fake_regenerate(content, old_lock, selected):
        result = json.loads(old_lock)

        result["packages"][""]["dependencies"]["yaml"] = "2.8.3"
        result["packages"]["node_modules/yaml"]["version"] = "2.8.3"

        return json.dumps(result)

    monkeypatch.setattr(
        "codedrift.updates.npm_pipeline.regenerate_lockfile",
        fake_regenerate,
    )

    result = prepare_npm_update(
        json.dumps(manifest),
        json.dumps(lockfile),
        updates,
    )

    assert json.loads(
        result["package.json"]
    )["dependencies"]["yaml"] == "2.8.3"

    assert json.loads(
        result["package-lock.json"]
    )["packages"]["node_modules/yaml"]["version"] == "2.8.3"


def test_reject_stale_lockfile():
    manifest, lockfile, updates = sample_data()

    lockfile["packages"]["node_modules/yaml"]["version"] = "2.8.1"

    with pytest.raises(UpdateError):
        prepare_npm_update(
            json.dumps(manifest),
            json.dumps(lockfile),
            updates,
        )


def test_reject_stale_constraint():
    manifest, lockfile, updates = sample_data()

    lockfile["packages"][""]["dependencies"]["yaml"] = "^2.8.2"

    with pytest.raises(UpdateError):
        prepare_npm_update(
            json.dumps(manifest),
            json.dumps(lockfile),
            updates,
        )
