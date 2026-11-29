"""Replay selected fields from a real failed provider run without generating new grades."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from grader.assessment import Findings, Release, assess, validate
from grader.conversation import prepare
from grader.diagnostics import inspect_run
from grader.evidence import excluded_turn_ids, grading_transcript, separate_unavailable_information
from grader.output_schema import output_schema

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/review_audit_leak.json"


class SavedFailureRegression(unittest.TestCase):
    def setUp(self):
        self.recording = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.snapshot = self.recording["snapshot"]
        self.stages = {stage["stage"]: stage for stage in self.recording["trace"]}
        self.integrity = self.stages["integrity"]["output"]

    def test_recorded_failure_exposes_audit_leak_and_conflicting_integrity_classification(self):
        result = inspect_run(self.snapshot, self.recording["report"], self.recording["trace"])
        self.assertTrue(result["review_input_passes_code_validation"])
        self.assertEqual(result["current_strengths_sent_to_reviewer"], 0)
        self.assertEqual(result["removed_proposals_sent_to_reviewer"], 1)
        self.assertEqual(result["rejection_reasons_matching_removed_proposals"], ["unsupported_feedback"])
        self.assertEqual(result["patient_uncertainty_transcription_conflicts"], 1)
        self.assertEqual(result["explicitly_unverified_turn_ids"], [11, 18, 23])
        self.assertEqual(result["model_calls_made_by_this_inspection"], 0)

    def test_missing_patient_information_is_not_a_blanket_transcription_failure(self):
        original = copy.deepcopy(self.integrity)
        blocking, observations = separate_unavailable_information(
            self.integrity["integrity_flags"], self.integrity["unavailable_information"], self.snapshot["turns"],
        )
        self.assertEqual(blocking, [])
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["original_flag"], self.integrity["integrity_flags"][0])
        self.assertEqual(self.integrity, original)
        self.assertIn(11, excluded_turn_ids(self.snapshot["turns"]))

    def test_other_integrity_findings_remain_blocking(self):
        flag = copy.deepcopy(self.integrity["integrity_flags"][0])
        flag["reason"] = "contradiction"
        blocking, observations = separate_unavailable_information(
            [flag], self.integrity["unavailable_information"], self.snapshot["turns"],
        )
        self.assertEqual(blocking, [flag])
        self.assertEqual(observations, [])

    def test_unverified_source_text_is_masked_without_losing_any_turn(self):
        original = copy.deepcopy(self.snapshot["turns"])
        masked = grading_transcript(original)
        self.assertEqual([turn["id"] for turn in masked], [turn["id"] for turn in original])
        for before, after in zip(original, masked):
            if before["id"] in {11, 18, 23}:
                self.assertNotEqual(after["text"], before["text"])
                self.assertTrue(after["excluded_from_assessment"])
            else:
                self.assertEqual(before, after)
        self.assertEqual(original, self.snapshot["turns"])

    def test_unverified_turn_cannot_support_a_rating_despite_containing_an_exact_quote(self):
        request = json.loads(self.stages["review"]["messages"][1]["content"])
        findings = copy.deepcopy(request["findings"])
        findings["integrity_flags"] = []
        findings["criteria"]["clinical_relevant_history"].update(
            status="rated", score=1, evidence=[
                {"turn_id": 20, "quote": "So, do you like to smoke regularly"},
                {"turn_id": 11, "quote": "I don’t really have that detail to give you"},
            ],
        )
        with self.assertRaisesRegex(ValueError, "unreliable citation"):
            validate(Findings.model_validate(findings), Release.model_validate(self.snapshot["release"]), self.snapshot["turns"])

    def test_generation_schema_excludes_unverified_ids_from_grading_citations(self):
        release = Release.model_validate(self.snapshot["release"])
        schema = output_schema(Findings.model_json_schema(), "grading", release, self.snapshot["turns"], True)
        allowed = schema["$defs"]["Citation"]["properties"]["turn_id"]["enum"]
        self.assertTrue({11, 18, 23}.isdisjoint(allowed))
        self.assertIn(20, schema["$defs"]["StudentCitation"]["properties"]["turn_id"]["enum"])

    def test_current_pipeline_does_not_send_removed_feedback_to_the_reviewer(self):
        # Actual old outputs are adapter inputs for this regression, not new inference.
        replies = [self.stages[name]["output"] for name in ("integrity", "grading", "review")]
        with patch.dict("os.environ", MOCK="0"), \
             patch("grader.assessment.llm.text_model", return_value=("openai", "gpt-4o-mini")), \
             patch("grader.assessment.llm.complete_json", side_effect=replies) as model, \
             patch("grader.assessment.store.log_assessment_stage"):
            snapshot = prepare(copy.deepcopy(self.snapshot), "chest_discomfort")
            report = assess(snapshot)
        self.assertEqual(model.call_count, 3)
        review_input = json.loads(model.call_args_list[-1].args[0][1]["content"])
        self.assertNotIn("validation_adjustments", review_input)
        self.assertEqual(review_input["findings"]["strengths"], [])
        self.assertEqual(review_input["findings"]["integrity_flags"], [])
        self.assertEqual(review_input["integrity"]["excluded_turn_ids"], [11, 18, 23])
        self.assertEqual(report["integrity_observations"][0]["kind"], "patient_information_unavailable")
        self.assertEqual(report["excluded_turn_ids"], [11, 18, 23])
        # A recorded rejection remains a rejection: no substituted successful grade.
        self.assertEqual(report["reason_codes"], ["review_flagged", "unsupported_feedback"])
        self.assertIsNone(report["grading"]["percentage"])
