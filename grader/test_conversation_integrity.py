"""Regressions for confusion between transcript IDs and case facts in conversation-only mode."""
import unittest
from unittest.mock import patch

from grader.assessment import ConversationIntegrity, assess
from grader.conversation import build_context
from grader.test_pipeline import station


class ConversationIntegrityRegression(unittest.TestCase):
    def snapshot(self):
        snapshot = station()
        snapshot.pop("release")
        snapshot["transcript_complete"] = None
        return snapshot

    def run_result(self, integrity):
        snapshot = self.snapshot()
        context = build_context(snapshot)
        grading = {
            "criteria": {key: {"status": "rated" if key == "opening" else "unable_to_assess",
                               "score": 2 if key == "opening" else None,
                               "rationale": "Observed invitation" if key == "opening" else "Missing context",
                               "question_turn_id": None,
                               "evidence": [{"turn_id": 4, "quote": "Where shall we start?"}]
                               if key == "opening" else []} for key in context.criteria},
            "integrity_flags": [], "strengths": [], "actions": [],
        }
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", side_effect=[integrity, grading,
                   {"verdict": "supported", "reason_codes": []}]) as model, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(snapshot)
        return report, model

    def test_schema_forbids_nonempty_case_indices(self):
        schema = ConversationIntegrity.model_json_schema()
        self.assertEqual(schema["properties"]["available_fact_indices"]["maxItems"], 0)

    def test_every_stage_explicitly_requests_json(self):
        report, model = self.run_result({"integrity_flags": [], "available_fact_indices": []})
        self.assertEqual(model.call_count, 3)
        self.assertNotIn("unsupported_assessment", report["reason_codes"])
        for call in model.call_args_list:
            self.assertIn("Return a JSON object matching output_schema", call.args[0][0]["content"])

    def test_unavailable_patient_information_preserves_observed_student_credit(self):
        report, model = self.run_result({"integrity_flags": [], "unavailable_information": [
            {"turn_id": 2, "quote": "I am unsure."}]})
        self.assertEqual(model.call_count, 3)
        self.assertEqual(report["criteria"]["opening"]["score"], 2)
        self.assertEqual(report["available_fact_indices"], [])
        self.assertEqual(report["unavailable_information"][0]["turn_id"], 2)

    def test_bad_fact_indices_have_a_specific_validation_failure(self):
        report, model = self.run_result({"integrity_flags": [], "available_fact_indices": [4, 6, 8, 11]})
        self.assertEqual(model.call_count, 1)
        self.assertEqual(report["validation_failure"]["stage"], "integrity")
        self.assertTrue(any(item.get("path") == "available_fact_indices"
                            for item in report["validation_failure"]["issues"]))
        self.assertIsNone(report["criteria"]["opening"]["score"])

    def test_disclosure_failure_requires_case_truth(self):
        report, model = self.run_result({"integrity_flags": [{
            "reason": "disclosure_failure", "affected": ["opening"],
            "evidence": [{"turn_id": 2, "quote": "I am unsure."}]}]})
        self.assertEqual(model.call_count, 1)
        self.assertEqual(report["validation_failure"]["stage"], "integrity")
        self.assertEqual(report["reason_codes"], ["unsupported_assessment"])

    def test_missing_information_requires_exact_patient_evidence(self):
        report, model = self.run_result({"integrity_flags": [], "unavailable_information": [
            {"turn_id": 4, "quote": "Where shall we start?"}]})
        self.assertEqual(model.call_count, 1)
        self.assertEqual(report["validation_failure"]["issues"][0]["message"],
                         "Unavailable information requires an exact patient quotation")
