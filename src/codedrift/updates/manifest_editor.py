import os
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


def is_requirements_manifest(source):
    parts = source.split("/")
    filename = parts[-1].lower()

    return bool(
        re.fullmatch(
            r"requirements(?:[-_][\w-]+)?\.txt",
            filename
        )
        or (
            len(parts) > 1
            and parts[-2] == "requirements"
            and filename.endswith(".txt")
        )
    )


def is_supported_npm_update(dependency):
    from codedrift.updates.npm_editor import (
        npm_version,
        npm_constraint,
        NPM_GROUPS,
    )

    if dependency.get("ecosystem") != "npm":
        return False

    if dependency.get("source", "").split("/")[-1] != "package.json":
        return False

    if dependency.get("version_source") != "package-lock.json":
        return False

    if dependency.get("group") not in NPM_GROUPS:
        return False

    try:
        old = npm_version(dependency.get("baseline_version"))
        new = npm_version(dependency.get("latest_release"))

        npm_constraint(
            dependency.get("constraint", ""),
            dependency["latest_release"],
        )

        return new > old

    except (UpdateError, ValueError, TypeError):
        return False


def get_available_updates(report):
    updates = []

    for index, dependency in enumerate(
        report.get("dependencies", [])
    ):
        if dependency.get("comparison_status") != "update_available":
            continue

        source = dependency.get("source", "")
        ecosystem = dependency.get("ecosystem")
        baseline = dependency.get("baseline_version")
        latest = dependency.get("latest_release")

        if not baseline or not latest:
            continue

        python_supported = (
            ecosystem == "pypi"
            and is_requirements_manifest(source)
            and dependency.get("constraint") == "==" + baseline
        )

        npm_supported = (
            os.getenv("CODEDRIFT_ENABLE_LOCAL_NPM") == "1"
            and is_supported_npm_update(dependency)
        )

        if dependency.get("candidate_security_status") != "no_known_vulnerabilities":
            continue

        if not (python_supported or npm_supported):
            continue

        updates.append({
            "id": index,
            "name": dependency["name"],
            "ecosystem": ecosystem,
            "source": source,
            "group": dependency.get("group", "runtime"),
            "constraint": dependency.get("constraint"),
            "old_version": baseline,
            "new_version": latest,
            "risk_level": dependency.get("risk_level", "UNKNOWN"),
            "breaking_count": dependency.get("api_breaking_count"),
            "security_status": dependency.get("security_status"),
            "candidate_security_status": dependency.get(
                "candidate_security_status"
            ),
            "recommendation": dependency.get(
                "upgrade_recommendation"
            ),
            "impact_score": dependency.get("impact_score"),
            "api_analysis_status": dependency.get(
                "api_analysis_status"
            ),
        })

    return updates


def get_unsupported_updates(report):
    supported_ids = {
        item["id"]
        for item in get_available_updates(report)
    }

    unsupported = []

    for index, dependency in enumerate(
        report.get("dependencies", [])
    ):
        if dependency.get("comparison_status") != "update_available":
            continue

        if index in supported_ids:
            continue

        ecosystem = dependency.get("ecosystem")
        source = dependency.get("source", "")

        if dependency.get("candidate_security_status") == "vulnerable":
            reason = "Candidate version contains known vulnerabilities."
        elif dependency.get("candidate_security_status") != "no_known_vulnerabilities":
            reason = "Candidate security is unverified. Run a fresh online scan."
        elif ecosystem == "npm":
            reason = (
                "Requires isolated npm resolution."
                if is_supported_npm_update(dependency)
                else "Unsupported npm constraint, group or lockfile baseline."
            )
        elif ecosystem == "maven":
            reason = "Maven automated updates are not yet supported."
        elif source.endswith("pyproject.toml"):
            reason = "pyproject.toml automated updates are not yet supported."
        else:
            reason = "Unsupported manifest or version constraint."

        unsupported.append({
            "id": index,
            "name": dependency.get("name"),
            "ecosystem": ecosystem,
            "source": source,
            "old_version": dependency.get("baseline_version"),
            "new_version": dependency.get("latest_release"),
            "reason": reason,
        })

    return unsupported
