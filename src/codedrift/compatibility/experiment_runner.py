import argparse
import json
import subprocess
import uuid

from datetime import datetime, timezone
from pathlib import Path


def execute(command, timeout=300):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

        return {
            "exit_code": result.returncode,
            "output": result.stdout + result.stderr,
            "timed_out": False,
        }

    except subprocess.TimeoutExpired:
        return {
            "exit_code": None,
            "output": "Execution timed out.",
            "timed_out": True,
        }


def build_image(directory, version, image, build_arg):
    return execute([
        "docker", "build",
        "--build-arg", f"{build_arg}={version}",
        "-t", image,
        str(directory),
    ], timeout=600)


def run_tests(image):
    name = f"codedrift-test-{uuid.uuid4().hex[:12]}"

    try:
        return execute([
            "docker", "run",
            "--name", name,
            "--rm",
            "--network", "none",
            "--memory", "256m",
            "--cpus", "1",
            "--pids-limit", "64",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            image,
        ], timeout=120)

    finally:
        execute([
            "docker", "rm", "-f", name
        ], timeout=30)


def classify(result):
    if result["timed_out"]:
        return "timeout"

    output = result["output"]

    if result["exit_code"] == 0 and "Ran " in output:
        if "Ran 0 tests" not in output and "\nOK" in output:
            return "passed"

    if result["exit_code"] == 1:
        if "Ran " in output and "FAILED (" in output:
            return "failed"

    return "invalid"


def run_experiment(directory, package, baseline, candidate, build_arg):
    experiment_id = uuid.uuid4().hex[:12]

    baseline_image = f"codedrift-exp-{experiment_id}-baseline"
    candidate_image = f"codedrift-exp-{experiment_id}-candidate"

    result = {
        "experiment_id": experiment_id,
        "package": package,
        "baseline_version": baseline,
        "candidate_version": candidate,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "baseline_tests_passed": None,
        "candidate_tests_passed": None,
        "status": "invalid",
        "label": None,
    }

    try:
        print("Building baseline environment...", flush=True)

        result["baseline_build"] = build_image(
            directory, baseline, baseline_image, build_arg
        )

        if result["baseline_build"]["exit_code"] != 0:
            result["status"] = "baseline_build_failed"
            return result

        print("Running baseline tests...", flush=True)

        result["baseline_test"] = run_tests(baseline_image)

        baseline_status = classify(result["baseline_test"])

        if baseline_status != "passed":
            result["status"] = f"baseline_{baseline_status}"
            return result

        result["baseline_tests_passed"] = True

        print("Building candidate environment...", flush=True)

        result["candidate_build"] = build_image(
            directory, candidate, candidate_image, build_arg
        )

        if result["candidate_build"]["exit_code"] != 0:
            result["status"] = "candidate_build_failed"
            return result

        print("Running candidate tests...", flush=True)

        result["candidate_test"] = run_tests(candidate_image)

        candidate_status = classify(result["candidate_test"])

        if candidate_status not in {"passed", "failed"}:
            result["status"] = f"candidate_{candidate_status}"
            return result

        result["candidate_tests_passed"] = candidate_status == "passed"
        result["label"] = int(candidate_status == "failed")
        result["status"] = "completed"

        return result

    finally:
        execute([
            "docker", "image", "rm",
            baseline_image, candidate_image,
        ], timeout=60)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--directory", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--build-arg", required=True)

    parser.add_argument(
        "--output",
        default="data/ml/compatibility_experiments.json",
    )

    args = parser.parse_args()

    directory = Path(args.directory).resolve()

    if not (directory / "Dockerfile").is_file():
        raise SystemExit("Experiment Dockerfile not found.")

    result = run_experiment(
        directory,
        args.package,
        args.baseline,
        args.candidate,
        args.build_arg,
    )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    records = []

    if output.exists():
        records = json.loads(
            output.read_text(encoding="utf-8-sig")
        )

    records.append(result)

    temporary = output.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(records, indent=2),
        encoding="utf-8",
    )

    temporary.replace(output)

    print("\nExperiment completed")
    print("Package:", result["package"])
    print("Baseline:", result["baseline_version"])
    print("Candidate:", result["candidate_version"])
    print("Baseline passed:", result["baseline_tests_passed"])
    print("Candidate passed:", result["candidate_tests_passed"])
    print("Status:", result["status"])
    print("Label:", result["label"])
    print("Results saved:", output)


if __name__ == "__main__":
    main()
