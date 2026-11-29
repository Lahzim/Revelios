"""Read-only inspection of real saved runs. No model calls, retries or new grades."""

import argparse
import json

from db import store
from grader.assessment import Findings, Release, validate
from grader.evidence import excluded_turn_ids, separate_unavailable_information


def inspect_run(snapshot: dict, report: dict, trace: list[dict]) -> dict:
    stages = {item["stage"]: item for item in trace}
    review_input = {}
    if stages.get("review", {}).get("messages"):
        review_input = json.loads(stages["review"]["messages"][1]["content"])
    errors = []
    clean = False
    findings = review_input.get("findings")
    if findings is not None:
        try:
            validate(Findings.model_validate(findings), Release.model_validate(snapshot["release"]), snapshot["turns"])
            clean = True
        except (ValueError, TypeError, KeyError) as error:
            errors.append(type(error).__name__)
    historical = review_input.get("validation_adjustments", [])
    historical_reasons = {item["reason"].replace(" ", "_") for item in historical}
    review = stages.get("review", {}).get("output", {})
    reasons = set(review.get("reason_codes", []))
    original_integrity = stages.get("integrity", {}).get("output", {})
    _, conflicts = separate_unavailable_information(
        original_integrity.get("integrity_flags", []), original_integrity.get("unavailable_information", []),
        snapshot["turns"],
    )
    return {
        "session_id": snapshot["session_id"], "profile": snapshot.get("assessment_profile"),
        "model": snapshot.get("model"), "prompt_version": snapshot["release"]["prompt_version"],
        "result_status": report["status"], "result_reasons": report.get("reason_codes", []),
        "review_input_passes_code_validation": clean, "review_input_errors": errors,
        "current_strengths_sent_to_reviewer": len((findings or {}).get("strengths", [])),
        "current_actions_sent_to_reviewer": len((findings or {}).get("actions", [])),
        "removed_proposals_sent_to_reviewer": len(historical),
        "rejection_reasons_matching_removed_proposals": sorted(reasons & historical_reasons),
        "patient_uncertainty_transcription_conflicts": len(conflicts),
        "explicitly_unverified_turn_ids": sorted(excluded_turn_ids(snapshot["turns"])),
        "closure_required": not snapshot["release"]["criteria"].get("synthesis", {}).get("allow_na", True),
        "stages_recorded": list(stages), "model_calls_made_by_this_inspection": 0,
    }


def main():
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    run = store.get_lab_run(args.run)
    if run is None or run["report"] is None:
        parser.error("Supply a completed assessment lab run ID")
    print(json.dumps(inspect_run(run["snapshot"], run["report"], store.get_assessment_trace(args.run)), indent=2))


if __name__ == "__main__":
    main()
