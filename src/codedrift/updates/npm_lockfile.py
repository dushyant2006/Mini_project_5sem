import json
import re
import os
import shutil
import tempfile
import subprocess
from pathlib import Path

from codedrift.updates.manifest_editor import UpdateError
from codedrift.updates.npm_editor import NPM_GROUPS


def validate_registry_dependencies(data):
    if data.get("workspaces"):
        raise UpdateError("npm workspaces are not supported.")

    if data.get("overrides"):
        raise UpdateError("npm overrides require manual review.")

    for section in (
        "dependencies",
        "devDependencies",
        "optionalDependencies",
        "peerDependencies",
    ):
        dependencies = data.get(section, {})

        for name, constraint in dependencies.items():
            if not re.fullmatch(
                r"(?:@[a-zA-Z0-9_.-]+/)?[a-zA-Z0-9][a-zA-Z0-9_.-]*",
                name
            ):
                raise UpdateError("Unsupported npm package name.")

            if not isinstance(constraint, str) or not re.fullmatch(
                r"[0-9.^~<>=*xX| ,+-]+",
                constraint
            ):
                raise UpdateError(
                    f"Unsupported dependency source for {name}."
                )


def validate_lockfile(data):
    if data.get("lockfileVersion") not in (2, 3):
        raise UpdateError("Unsupported npm lockfile version.")

    packages = data.get("packages")

    if not isinstance(packages, dict):
        raise UpdateError("Invalid npm lockfile.")

    for path, package in packages.items():
        if package.get("link"):
            raise UpdateError("Linked packages are not supported.")

        resolved = package.get("resolved", "")

        if resolved and not resolved.startswith(
            "https://registry.npmjs.org/"
        ):
            raise UpdateError("Non-registry dependency detected.")

        validate_registry_dependencies(package)


def validate_updated_versions(manifest, lockfile, updates):
    root = lockfile["packages"].get("", {})

    for item in updates:
        name = item["name"]
        section = NPM_GROUPS[item["group"]]

        expected = manifest[section][name]
        declared = root.get(section, {}).get(name)

        if expected != declared:
            raise UpdateError(
                f"Lockfile declaration mismatch for {name}."
            )

        package = lockfile["packages"].get(
            f"node_modules/{name}", {}
        )

        if package.get("version") != item["new_version"]:
            raise UpdateError(
                f"Unexpected resolved version for {name}."
            )


def regenerate_lockfile(
    manifest_content,
    lockfile_content,
    updates
):
    manifest = json.loads(manifest_content)
    original_lock = json.loads(lockfile_content)

    validate_registry_dependencies(manifest)
    validate_lockfile(original_lock)

    npm = shutil.which("npm")

    if not npm:
        raise UpdateError("npm is not installed.")

    # Do not inherit GitHub credentials or npm tokens.
    allowed = {
        "PATH", "SYSTEMROOT", "WINDIR",
        "COMSPEC", "PATHEXT", "TEMP", "TMP", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS", "OS"
    }

    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in allowed
    }

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)

        environment["APPDATA"] = temp
        environment["LOCALAPPDATA"] = temp
        environment["HOME"] = temp
        environment["USERPROFILE"] = temp

        clean_manifest = dict(manifest)

        clean_manifest.pop("scripts", None)
        clean_manifest.pop("config", None)

        (root / "package.json").write_text(
            json.dumps(clean_manifest, indent=2),
            encoding="utf-8"
        )

        (root / "package-lock.json").write_text(
            lockfile_content,
            encoding="utf-8"
        )

        user_config = root / "user.npmrc"
        global_config = root / "global.npmrc"

        user_config.write_text("", encoding="utf-8")
        global_config.write_text("", encoding="utf-8")

        command = [
            npm,
            "install",
            "--package-lock-only",
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
            "--registry=https://registry.npmjs.org/",
            f"--userconfig={user_config}",
            f"--globalconfig={global_config}",
            f"--cache={root / 'cache'}",
            "--fetch-retries=0",
        ]

        try:
            result = subprocess.run(
                command,
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                timeout=120,
                shell=False
            )
        except subprocess.TimeoutExpired:
            raise UpdateError(
                "npm dependency resolution timed out."
            ) from None
        except OSError:
            raise UpdateError(
                "Unable to start npm."
            ) from None

        if result.returncode != 0:
            print("npm exit code:", result.returncode)
            print("npm stderr:", result.stderr[-3000:])
            print("npm stdout:", result.stdout[-1000:])
            raise UpdateError(
                "npm could not resolve compatible dependencies."
            )

        lock_path = root / "package-lock.json"

        if lock_path.stat().st_size > 10_000_000:
            raise UpdateError("Generated lockfile is too large.")

        updated = json.loads(
            lock_path.read_text(encoding="utf-8")
        )

        validate_lockfile(updated)

        validate_updated_versions(
            manifest,
            updated,
            updates
        )

        return json.dumps(
            updated,
            indent=2,
            ensure_ascii=False
        ) + "\n"
