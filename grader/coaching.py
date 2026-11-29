"""Learner-facing evidence views and conservative comparisons of completed attempts."""

from grader.assessment import Findings, Release, fingerprint, validate
from grader.scoring import summarize
from grader.status import processing_status


def debrief(snapshot: dict, report: dict, *, practice_grade: bool = False) -> dict:
    try:
        release = Release.model_validate(snapshot["release"]) if snapshot.get("release") else None
    except ValueError:
        if not practice_grade:
            raise
        release = None
    turns = snapshot["turns"]
    valid = False
    if release and not report.get("mock"):
        try:
            findings = Findings.model_validate(
                {
                    **{key: report[key] for key in ("criteria", "integrity_flags", "strengths", "actions")},
                    "diagnosis_claims": report.get("diagnosis_claims", []),
                }
            )
            validate(findings, release, turns)
            valid = True
        except (ValueError, KeyError):
            pass
    cards = []
    if release:
        for key, card in release.criteria.items():
            rating = report.get("criteria", {}).get(key, {}) if valid else {}
            flags = [flag for flag in report.get("integrity_flags", []) if key in flag.get("affected", [])]
            score = rating.get("score") if rating.get("status") == "rated" and not flags else None
            cards.append(
                {
                    "id": key,
                    "title": card.scope,
                    "observable": card.observable,
                    "status": rating.get("status", "unable_to_assess") if not flags else "unable_to_assess",
                    "score": score,
                    "anchor": card.anchors[score] if type(score) is int else None,
                    "rationale": rating.get("rationale", "Reliable assessment evidence is unavailable."),
                    "evidence": rating.get("evidence", []),
                    "question_turn_id": rating.get("question_turn_id"),
                    "flags": flags,
                    "sources": report.get("source_mappings", {}).get(key, []),
                    "actions": [a for a in report.get("actions", []) if a["criterion"] == key] if valid else [],
                    "strengths": [a for a in report.get("strengths", []) if a["criterion"] == key] if valid else [],
                }
            )
    grading = summarize(snapshot, report, practice_grade=practice_grade)
    return {
        "session_id": snapshot["session_id"],
        "case_id": snapshot.get("case_id"),
        "persona_id": snapshot.get("persona_id"),
        "status": report["status"],
        "mock": bool(report.get("mock")),
        "reason_codes": report.get("reason_codes", []),
        "transcript": turns,
        "criteria": cards,
        "integrity_flags": report.get("integrity_flags", []),
        "reflection": report.get("reflection", {}),
        "evidence_validated": valid,
        "assessment_scope": report.get("assessment_scope", "case"),
        "case_consistency": report.get("case_consistency", "unverified"),
        "diagnosis_claims": report.get("diagnosis_claims", []) if valid else [],
        "grading": grading,
        "processing": processing_status(snapshot, report, [stage["stage"] for stage in report.get("stages", [])], grading=grading),
        "rubric": {key: card.model_dump() for key, card in release.criteria.items()} if release else {},
        "sources": {
            **({key: item.resource.model_dump() for key, item in release.resource_pack.resources.items()}
               if release and release.resource_pack else {}),
            **({key: resource.model_dump() for key, resource in release.reference_context.items()} if release else {}),
        },
        "transcript_complete": report.get("transcript_complete", snapshot.get("transcript_complete")),
        "transcript_policy": release.transcript_policy if release else "verified",
        "diagnosis_given": report.get("diagnosis_given", ""),
        "assessment_context": {
            "profile": snapshot.get("assessment_profile"),
            "case_context_included": bool(snapshot.get("case_context")),
            "persona_context_included": bool(release and release.persona_context),
        },
        "excluded_turn_ids": report.get("excluded_turn_ids", []),
        "integrity_observations": [
            {"kind": observation["kind"], "reason": observation["reason"]}
            for observation in report.get("integrity_observations", [])
        ],
    }


def retry_target(snapshot: dict, report: dict, criterion: str, turn_id: int) -> dict:
    view = debrief(snapshot, report)
    card = next((item for item in view["criteria"] if item["id"] == criterion), None)
    if not view["evidence_validated"] or not card or card["score"] is None:
        raise ValueError("This criterion needs reliable assessment evidence before a retry")
    evidence_ids = {ref["turn_id"] for ref in card["evidence"]}
    turn = next((turn for turn in snapshot["turns"] if turn["id"] == turn_id), None)
    if not turn or turn["role"] != "student" or turn_id not in evidence_ids:
        raise ValueError("Choose a cited student question as the retry point")
    index = snapshot["turns"].index(turn)
    return {
        "criterion_id": criterion,
        "turn_id": turn_id,
        "prefix": snapshot["turns"][:index],
        "original_question": turn["text"],
        "objective": card["observable"],
    }


def compare(before_input: dict, before_report: dict, after_input: dict, after_report: dict, criterion: str) -> dict:
    result = {
        "before_session_id": before_input["session_id"],
        "after_session_id": after_input["session_id"],
        "criterion_id": criterion,
        "status": "unable_to_compare",
        "reason_codes": [],
    }
    identity = ("case_id", "case_version", "persona_id", "persona_version")
    if before_input["session_id"] == after_input["session_id"]:
        result["reason_codes"] = ["same_attempt"]
        return result
    if any(before_input.get(k) != after_input.get(k) for k in identity):
        result["reason_codes"] = ["station_changed"]
        return result
    # Compare the actual approved artifacts, including prompts and anchors.
    if (
        not before_input.get("release")
        or not after_input.get("release")
        or fingerprint(before_input["release"]) != fingerprint(after_input["release"])
    ):
        result["reason_codes"] = ["assessment_materials_changed"]
        return result
    if any(before_input.get(k) != after_input.get(k) for k in ("model", "provider", "policy_sha256", "protocol")):
        result["reason_codes"] = ["assessment_configuration_changed"]
        return result
    before = debrief(before_input, before_report)
    after = debrief(after_input, after_report)
    selected = []
    for view in (before, after):
        card = next((item for item in view["criteria"] if item["id"] == criterion), None)
        if not view["evidence_validated"] or not card or card["score"] is None:
            result["reason_codes"] = ["criterion_unavailable"]
            return result
        selected.append(card)
    earlier, later = selected
    # An ordinal anchor change describes the observed attempts, without inferring competence.
    direction = "higher_anchor" if later["score"] > earlier["score"] else "lower_anchor"
    if later["score"] == earlier["score"]:
        direction = "same_anchor"
    return {
        **result,
        "status": "compared",
        "direction": direction,
        "before": earlier,
        "after": later,
        "scope": "Observed behavior in these two attempts",
    }
