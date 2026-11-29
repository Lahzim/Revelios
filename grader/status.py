"""Learner-safe processing status, distinct from the student's performance."""

STAGES = ("integrity", "grading", "review")


def processing_status(snapshot, report, completed=(), *, active=False, grading=None):
    done = [stage for stage in STAGES if stage in completed]
    result = {"state": "not_started", "terminal": False, "stage": None,
              "completed_stages": done, "reason_codes": []}
    if report is not None:
        reasons = report.get("reason_codes") or []
        result.update(state="completed", terminal=True, reason_codes=reasons)
        if report.get("mock"):
            return {**result, "title": "Demonstration complete", "message": "No measured grades are supplied in demonstration mode."}
        if "provider_request_rejected" in reasons:
            return {**result, "title": "Assessment request rejected",
                    "message": "The assessment service rejected the request before it produced reviewed scores. You can retry the saved interview."}
        if grading and grading.get("status") == "provisional":
            return {**result, "title": "Provisional practice grade", "message": grading["reason"]}
        if "review_flagged" in reasons:
            return {**result, "stage": "review", "title": "Assessment finished — grades withheld",
                    "message": "All assessment stages finished, but automated review did not approve the proposed scores. "
                               "This is an assessment-quality issue, not a student grade. The assessment is no longer running."}
        if grading and grading.get("percentage") is not None:
            return {**result, "title": "Assessment complete", "message": "Your saved transcript has been assessed. The percentages and evidence are ready."}
        if grading and any(value is not None for value in grading.get("criterion_percentages", {}).values()):
            return {**result, "title": "Assessment finished — partial grades", "message": grading["reason"]}
        return {**result, "title": "Assessment finished without grades", "message": (
            "The assessment did not produce validated grades. It is no longer running. "
            "See the processing details below; this is not a student score."
        )}
    if active:
        stage = next((stage for stage in STAGES if stage not in done), "review")
        return {**result, "state": "running", "stage": stage, "title": "Assessment in progress",
                "message": {"integrity": "Checking the saved transcript and case context.",
                            "grading": "Assessing the transcript against the rubric.",
                            "review": "Reviewing the proposed grades and their evidence."}[stage]}
    if snapshot is not None:
        return {**result, "state": "stopped", "title": "No assessment is currently running",
                "message": "Your input is saved, but no result is available yet. Continue with the same answers to request a result."}
    return {**result, "title": "Answers ready to submit", "message": "Assessment has not started yet."}
