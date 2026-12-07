import re

from packaging.version import Version
from packaging.utils import canonicalize_name


class UpdateError(Exception):
    pass


def update_requirement(content, name, old_version, new_version):

    old = Version(old_version)
    new = Version(new_version)

    if new <= old:
        raise UpdateError("Candidate must be newer than baseline")

    pattern = re.compile(
        r"^(\s*)([A-Za-z0-9_.-]+)(\s*==\s*)"
        r"([A-Za-z0-9_.+!-]+)([ \t]*(?:#.*)?)$"
    )

    lines = content.splitlines(keepends=True)
    matches = []

    for index, raw_line in enumerate(lines):

        line = raw_line.rstrip("\r\n")
        ending = raw_line[len(line):]

        match = pattern.fullmatch(line)

        if not match:
            continue

        prefix, package, operator, version, suffix = match.groups()

        if canonicalize_name(package) != canonicalize_name(name):
            continue

        if version != old_version:
            raise UpdateError(
                f"Baseline changed for {name}. Rescan required."
            )

        matches.append(index)

        lines[index] = (
            prefix
            + package
            + operator
            + new_version
            + suffix
            + ending
        )

    if len(matches) != 1:
        raise UpdateError(
            f"Expected exactly one supported declaration for {name}"
        )

    return "".join(lines)


def get_available_updates(report):

    updates = []

    for index, dependency in enumerate(
        report.get("dependencies", [])
    ):

        source = dependency.get("source", "")
        filename = source.split("/")[-1].lower()

        if (
            dependency.get("ecosystem") == "pypi"
            and dependency.get("comparison_status") == "update_available"
            and filename == "requirements.txt"
            and dependency.get("baseline_version")
            and dependency.get("latest_release")
            and dependency.get("constraint")
            == "==" + dependency["baseline_version"]
        ):

            updates.append({
                "id": index,
                "name": dependency["name"],
                "source": source,
                "old_version": dependency["baseline_version"],
                "new_version": dependency["latest_release"],
                "risk_level": dependency.get("risk_level", "UNKNOWN"),
                "breaking_count": dependency.get("api_breaking_count"),
                "security_status": dependency.get("security_status"),
            })

    return updates