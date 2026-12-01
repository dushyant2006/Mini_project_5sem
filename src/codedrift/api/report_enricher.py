import logging

from codedrift.ml.risk_predictor import enrich_report
from codedrift.guard.upgrade_policy import evaluate_upgrade_policy

logger = logging.getLogger(__name__)


def enrich_scan_report(report):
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