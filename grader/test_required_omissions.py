"""Regression for required criteria omitted in the saved transcript."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

import llm
from db import store
from grader.assessment import CriterionReview, Release, assess, resolve_criterion_review
from grader.conversation import prepare
from grader.evidence import OMISSION_CRITERIA, bare_opening_turn_ids
from grader.output_schema import output_schema

RECORDING = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/greeting_variant_omissions.json"


def test_live_session_trace_grades_missing_history_and_closure_after_hallo():
    record = json.loads(RECORDING.read_text(encoding="utf-8"))
    turns = record["turns"]
    outputs = record["outputs"]
    with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
        snapshot = prepare({"session_id": "offline-hallo", "turns": turns, "transcript_policy": "as_recorded",
                            "transcript_complete": True}, "chest_discomfort")
        release = Release.model_validate(snapshot["release"])
        assert bare_opening_turn_ids(release, turns) == {55, 57}
        legacy = release.model_copy(update={"prompt_version": "automatic-flow-15"})
        assert bare_opening_turn_ids(legacy, turns) == {57}
        with patch.object(llm, "_get_client", side_effect=AssertionError("No live API calls")), \
             patch.object(llm, "complete_json", side_effect=[outputs[k] for k in ("integrity", "grading", "review")]), \
             patch.object(store, "log_assessment_stage"):
            result = assess(snapshot)

    assert result["status"] == "assessed"
    assert set(result["record_verified_omissions"]) == release.criteria.keys() & OMISSION_CRITERIA
    assert [s["percentage"] for s in result["grading"]["sections"]][1:] == [0, 0]
    assert result["grading"]["percentage"] is not None
    assert result["criteria"]["synthesis"]["evidence"][0]["quote"] == turns[2]["text"]


def test_review_can_report_an_omission_when_the_student_record_contains_targeted_speech():
    turns = [{"id": 1, "role": "student", "text": "Does the discomfort spread to your arm?"},
             {"id": 2, "role": "patient", "text": "Yes."}]
    with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
        snapshot = prepare({"session_id": "offline-omission", "turns": turns, "transcript_policy": "as_recorded"},
                           "chest_discomfort")
    release = Release.model_validate(snapshot["release"])
    schema = output_schema(CriterionReview.model_json_schema(), "review", release, turns, True)
    decisions = schema["properties"]["criterion_reviews"]["properties"]
    assert {"$ref": "#/$defs/OmittedCriterionDecision"} in decisions["synthesis"]["anyOf"]
    assert {"$ref": "#/$defs/OmittedCriterionDecision"} not in decisions["clarification"]["anyOf"]
    raw = {"criterion_reviews": {key: {"decision": "accept", "rationale": "Independently checked."}
                                 for key in release.criteria},
           "content_review": {"feedback": "supported", "diagnosis_claims": "supported", "rationale": "Checked."}}
    raw["criterion_reviews"]["synthesis"] = {"decision": "omitted", "rationale": "No saved summary."}
    review, _ = resolve_criterion_review(raw, release, turns=turns)
    assert review.corrections["synthesis"].score == 0
    assert review.corrections["synthesis"].evidence[0].quote == turns[0]["text"]
    with pytest.raises(ValueError, match="outside the saved-record grading scope"):
        resolve_criterion_review(raw, release, turns=turns, compromised=frozenset({"synthesis"}))
