"""Regression for patient-volunteered details receiving student inquiry credit."""

import copy
import json
from pathlib import Path
from unittest.mock import patch

import llm
from db import store
from grader.assessment import CriterionReview, Release, assess
from grader.conversation import prepare
from grader.evidence import INQUIRY_CRITERIA, inquiry_omission_turn, separate_unsupported_contradictions
from grader.output_schema import output_schema

RECORDING = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/volunteered_history_credit.json"


def test_saved_broad_invitation_cannot_receive_positive_history_credit_or_lose_an_omission():
    recording = json.loads(RECORDING.read_text(encoding="utf-8"))
    outputs = recording["outputs"]
    with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
        snapshot = prepare({"session_id": "offline-volunteered-history", "turns": recording["turns"],
                            "transcript_policy": "as_recorded", "transcript_complete": True}, "chest_discomfort")
        release = Release.model_validate(snapshot["release"])
        review = copy.deepcopy(outputs["review"])
        # Optional applicability is explicitly reviewed by the new protocol.
        # Replay the old, conflicting history decisions to exercise containment.
        review["criterion_reviews"]["clarification"] = {
            "decision": "accept", "rationale": "No triggering unclear statement was found.",
        }
        with patch.object(llm, "_get_client", side_effect=AssertionError("No live model calls")), \
             patch.object(llm, "complete_json", side_effect=[outputs["integrity"], outputs["grading"], review]) as gateway, \
             patch.object(store, "log_assessment_stage"):
            report = assess(snapshot)

    assert gateway.call_count == 3
    assert report["integrity_flags"] == []
    assert report["integrity_observations"][0]["original_flag"] == outputs["integrity"]["integrity_flags"][0]
    assert report["criteria"]["clarification"]["status"] == "not_applicable"
    assert all(report["criteria"][key]["score"] == 0 for key in release.criteria.keys() & INQUIRY_CRITERIA)
    sections = {item["id"]: item for item in report["grading"]["sections"]}
    assert sections["history"]["percentage"] == 0
    assert sections["communication"]["percentage"] is not None
    assert report["grading"]["percentage"] is not None
    assert report["record_verified_omissions"]


def test_specific_questions_still_require_semantic_review_and_mixed_flags_keep_relevant_impact():
    recording = json.loads(RECORDING.read_text(encoding="utf-8"))
    with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
        prepared = prepare({"session_id": "offline-targeted", "transcript_policy": "as_recorded"}, "chest_discomfort")
    release = Release.model_validate(prepared["release"])
    turns = recording["turns"]
    assert inquiry_omission_turn(release, turns)["id"] == 53
    targeted = [*turns, {"id": 55, "role": "student", "text": "Okay. Does the discomfort spread anywhere?"}]
    assert inquiry_omission_turn(release, targeted) is None

    original = recording["outputs"]["integrity"]["integrity_flags"][0]
    mixed = {**original, "affected": [*original["affected"], "synthesis"]}
    blocking, audit = separate_unsupported_contradictions([mixed], turns, inquiry_only=True)
    assert blocking[0]["affected"] == ["synthesis"]
    assert audit[0]["original_flag"] == mixed

    decisions = output_schema(CriterionReview.model_json_schema(), "review", release, turns, True)
    fields = decisions["properties"]["criterion_reviews"]["properties"]
    assert fields["clinical_radiation"] == {"$ref": "#/$defs/AcceptedCriterionDecision"}
    # Since a0c4ae9 a not-applicable clarification goes through the normal review decision.
    assert fields["clarification"]["anyOf"][0] == {"$ref": "#/$defs/CriterionDecision"}
