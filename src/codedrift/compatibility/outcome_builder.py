import argparse
import json

from pathlib import Path

from packaging.utils import canonicalize_name
from packaging.version import Version

from codedrift.dependency.upgrade_analyzer import compare_dependency
from codedrift.repository.full_analyzer import analyze_dependency_impact
from codedrift.impact.symbol_resolver import resolve_repository
from codedrift.ml.risk_features import extract_risk_features


def analyze_exact_upgrade(directory, package, baseline, candidate):

    if Version(candidate) <= Version(baseline):
        raise ValueError("Candidate must be newer than baseline.")

    dependency = {
        "name": package,
        "ecosystem": "pypi",
        "baseline_version": baseline,
        "latest_release": candidate,
        "comparison_status": "update_available",
    }

    dependency.update(
        compare_dependency(
            dependency,
            baseline,
            candidate,
        )
    )

    if dependency["api_analysis_status"] != "completed":
        raise ValueError(
            dependency.get("api_analysis_error")
            or "API comparison incomplete."
        )

    changes = dependency["api_comparison"]["changes"]

    target_packages = {
        change["qualified_name"].split(".")[0]
        for change in changes
        if change.get("is_breaking") is True
    }

    resolution = resolve_repository(
        Path(directory).resolve(),
        target_packages=target_packages,
    )

    dependency.update(
        analyze_dependency_impact(
            dependency,
            resolution,
        )
    )

    features = extract_risk_features(dependency)

    if features is None:
        raise ValueError("Risk features unavailable.")

    return dependency, features


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--directory", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--package", required=True)

    parser.add_argument(
        "--experiments",
        default="data/ml/compatibility_experiments.json",
    )

    parser.add_argument(
        "--output",
        default="data/ml/pilot_outcomes.json",
    )

    args = parser.parse_args()

    directory = Path(args.directory).resolve()

    if not directory.is_dir():
        raise SystemExit("Experiment directory not found.")

    records = json.loads(
        Path(args.experiments).read_text(encoding="utf-8-sig")
    )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    outcomes = []

    if output.exists():
        outcomes = json.loads(
            output.read_text(encoding="utf-8-sig")
        )

    existing = {
        (
            item["repository"],
            canonicalize_name(item["dependency"]["name"]),
            item["dependency"]["baseline_version"],
            item["dependency"]["latest_release"],
        )
        for item in outcomes
    }

    added = 0

    for record in records:

        if canonicalize_name(record["package"]) != canonicalize_name(args.package):
            continue

        if record["status"] != "completed":
            continue

        if record["baseline_tests_passed"] is not True:
            continue

        if not isinstance(record["candidate_tests_passed"], bool):
            continue

        baseline = record["baseline_version"]
        candidate = record["candidate_version"]

        key = (
            args.repository,
            canonicalize_name(args.package),
            baseline,
            candidate,
        )

        if key in existing:
            continue

        print(
            f"Analyzing {args.package}: {baseline} -> {candidate}",
            flush=True,
        )

        try:
            dependency, features = analyze_exact_upgrade(
                directory,
                args.package,
                baseline,
                candidate,
            )

        except (ValueError, OSError) as error:
            print("Skipped:", error)
            continue

        outcomes.append({
            "experiment_id": record["experiment_id"],
            "repository": args.repository,
            "baseline_tests_passed": True,
            "candidate_tests_passed": record["candidate_tests_passed"],
            "controlled_upgrade": True,
            "dependency": dependency,
            "experiment_kind": "controlled_fixture",
        })

        existing.add(key)
        added += 1

        print("Features:", json.dumps(features))
        print("Observed label:", int(not record["candidate_tests_passed"]))

        temporary = output.with_suffix(".tmp")

        temporary.write_text(
            json.dumps(outcomes, indent=2),
            encoding="utf-8",
        )

        temporary.replace(output)

    print("New outcomes:", added)
    print("Total outcomes:", len(outcomes))


if __name__ == "__main__":
    main()
