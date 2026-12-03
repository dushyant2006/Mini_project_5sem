import json
import re

from codedrift.updates.manifest_editor import UpdateError


NPM_GROUPS = {
    "runtime": "dependencies",
    "development": "devDependencies",
    "dev": "devDependencies",
    "optional": "optionalDependencies",
}

VERSION_PATTERN = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"


def npm_version(value):
    if not isinstance(value, str):
        raise UpdateError("Invalid npm version.")

    if not re.fullmatch(VERSION_PATTERN, value):
        raise UpdateError("Unsupported npm version.")

    return tuple(map(int, value.split(".")))


def npm_constraint(constraint, new_version):
    match = re.fullmatch(
        r"([~^]?)(" + VERSION_PATTERN + r")",
        constraint
    )

    if not match:
        raise UpdateError("Unsupported npm version constraint.")

    npm_version(new_version)

    return match.group(1) + new_version


def update_package_json(content, updates):
    try:
        data = json.loads(content)
    except ValueError:
        raise UpdateError("Invalid package.json.") from None

    if not isinstance(data, dict):
        raise UpdateError("Invalid package.json structure.")

    for item in updates:
        name = item["name"]
        section = NPM_GROUPS.get(item["group"])

        if section is None:
            raise UpdateError("Unsupported npm dependency group.")

        dependencies = data.get(section, {})

        if dependencies.get(name) != item["constraint"]:
            raise UpdateError(
                f"Declaration changed for {name}. Rescan required."
            )

        if npm_version(item["new_version"]) <= npm_version(item["old_version"]):
            raise UpdateError("Candidate must be newer than baseline.")

        dependencies[name] = npm_constraint(
            item["constraint"],
            item["new_version"]
        )

    indentation = re.search(r'\n( +)"', content)
    indent = len(indentation.group(1)) if indentation else 2

    result = json.dumps(
        data,
        indent=indent,
        ensure_ascii=False
    ) + "\n"

    if "\r\n" in content:
        result = result.replace("\n", "\r\n")

    return result
