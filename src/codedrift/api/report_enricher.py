import logging

from codedrift.ml.risk_predictor import enrich_report
from codedrift.guard.upgrade_policy import evaluate_upgrade_policy

logger = logging.getLogger(__name__)


def recommend_upgrade(item):

    if item.get("comparison_status") != "update_available":
        return "not_applicable"

    status = item.get("candidate_security_status")

    if status == "vulnerable":
        return "avoid_candidate"

    if status != "no_known_vulnerabilities":
        return "security_unverified"

    if (
        item.get("api_breaking_count", 0)
        or item.get("risk_level") in {"HIGH", "CRITICAL"}
    ):
        return "migration_review_required"

    if item.get("impact_analysis_status") != "completed":
        return "compatibility_unverified"

    return "review_and_test"


def enrich_scan_report(report):

    for item in report.get("dependencies", []):
        item["upgrade_recommendation"] = recommend_upgrade(item)

    try:
        report = enrich_report(
            report,
            allow_demo=True
        )
    except Exception:
        logger.exception("ML prediction failed")

        report["ml_analysis"] = {
            "model_available": False,
            "predictions_completed": 0,
            "error": "ML prediction unavailable"
        }

    try:
        report["policy_result"] = evaluate_upgrade_policy(
            report
        )
    except Exception:
        logger.exception("Policy evaluation failed")

        report["policy_result"] = {
            "decision": "UNKNOWN",
            "blocking_violation_count": None,
            "warning_count": None,
            "violations": [],
            "error": "Policy evaluation unavailable"
        }

    return report