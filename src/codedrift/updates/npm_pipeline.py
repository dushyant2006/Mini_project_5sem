import json

from codedrift.updates.manifest_editor import UpdateError
from codedrift.updates.npm_editor import (
    update_package_json,
    NPM_GROUPS,
)
from codedrift.updates.npm_lockfile import (
    regenerate_lockfile,
    validate_lockfile,
    validate_registry_dependencies,
)


def prepare_npm_update(
    manifest_content,
    lockfile_content,
    updates,
):
    try:
        manifest = json.loads(manifest_content)
        lockfile = json.loads(lockfile_content)
    except ValueError:
        raise UpdateError("Invalid npm manifest or lockfile.") from None

    validate_registry_dependencies(manifest)
    validate_lockfile(lockfile)

    root = lockfile["packages"].get("", {})

    for item in updates:
        name = item["name"]
        section = NPM_GROUPS.get(item["group"])

        if section is None:
            raise UpdateError("Unsupported npm dependency group.")

        declared = root.get(section, {}).get(name)

        if declared != item["constraint"]:
            raise UpdateError(
                f"Lockfile declaration changed for {name}. Rescan required."
            )

        package = lockfile["packages"].get(
            f"node_modules/{name}", {}
        )

        if package.get("version") != item["old_version"]:
            raise UpdateError(
                f"Locked version changed for {name}. Rescan required."
            )

    updated_manifest = update_package_json(
        manifest_content,
        updates,
    )

    updated_lockfile = regenerate_lockfile(
        updated_manifest,
        lockfile_content,
        updates,
    )

    return {
        "package.json": updated_manifest,
        "package-lock.json": updated_lockfile,
    }
