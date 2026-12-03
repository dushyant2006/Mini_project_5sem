import pytest

from codedrift.updates.npm_lockfile import (
    validate_registry_dependencies,
    validate_lockfile,
    validate_updated_versions,
)
from codedrift.updates.manifest_editor import UpdateError


def test_registry_dependency():
    validate_registry_dependencies({
        "dependencies": {
            "react": "^19.2.0",
            "axios": "~1.6.0"
        }
    })


@pytest.mark.parametrize("constraint", [
    "file:../package",
    "git+https://example.com/repo.git",
    "https://example.com/package.tgz",
    "workspace:*",
    "npm:another-package@1.0.0",
])
def test_reject_external_dependency(constraint):
    with pytest.raises(UpdateError):
        validate_registry_dependencies({
            "dependencies": {
                "example": constraint
            }
        })


def test_reject_workspaces():
    with pytest.raises(UpdateError):
        validate_registry_dependencies({
            "workspaces": ["packages/*"]
        })


def test_valid_lockfile():
    validate_lockfile({
        "lockfileVersion": 3,
        "packages": {
            "": {},
            "node_modules/react": {
                "version": "19.2.0",
                "resolved": (
                    "https://registry.npmjs.org/"
                    "react/-/react-19.2.0.tgz"
                )
            }
        }
    })


def test_reject_external_lockfile():
    with pytest.raises(UpdateError):
        validate_lockfile({
            "lockfileVersion": 3,
            "packages": {
                "node_modules/example": {
                    "resolved": (
                        "https://example.com/package.tgz"
                    )
                }
            }
        })


def test_validate_updated_version():
    manifest = {
        "dependencies": {
            "react": "^19.2.0"
        }
    }

    lockfile = {
        "packages": {
            "": {
                "dependencies": {
                    "react": "^19.2.0"
                }
            },
            "node_modules/react": {
                "version": "19.2.0"
            }
        }
    }

    updates = [{
        "name": "react",
        "group": "runtime",
        "new_version": "19.2.0"
    }]

    validate_updated_versions(
        manifest, lockfile, updates
    )

    lockfile["packages"]["node_modules/react"]["version"] = "18.2.0"

    with pytest.raises(UpdateError):
        validate_updated_versions(
            manifest, lockfile, updates
        )
