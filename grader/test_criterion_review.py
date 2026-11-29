"""Criterion-scoped review protocol and publication safeguards. No live model calls."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import llm
from db import store
from grader.assessment import CriterionReview, Release, assess, resolve_criterion_review
from grader.conversation import prepare
from grader.lab import retry_prefix
from grader.output_schema import decode_output, output_schema


class CriterionReviewProtocol(unittest.TestCase):
    def setUp(self):
        # The saved two-turn interview that triggered the global review veto.
        self.turns = [
            {"id": 49, "idx": 1, "role": "student", "text": "This is Hello."},
            {"id": 50, "idx": 1, "role": "patient", "text": "Hi there. Thanks for asking. I’m James Carter, and I’m here because I’ve been feeling some tightness in my chest. It started earlier this week. I’m glad to be here, even if it’s a bit nerve-wracking. Ready when you are."},
        ]
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
            self.snapshot = prepare({"session_id": "offline-criterion-review", "turns": self.turns,
                                     "transcript_complete": True, "transcript_policy": "as_recorded"}, "chest_discomfort")
        self.release = Release.model_validate(self.snapshot["release"])
        self.grading = {"criteria": {key: {
            "status": "rated", "score": 0, "rationale": "Offline protocol judgment, not a reference grade.",
            "student_evidence": [{"turn_id": 49, "quote": "This is Hello."}], "evidence": [],
        } for key in self.release.criteria}, "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
        self.review = {
            "criterion_reviews": {key: {"decision": "accept", "rationale": "Judgment checked against its anchor."}
                                  for key in self.release.criteria},
            "corrections": {key: None for key in self.release.criteria},
            "content_review": {"feedback": "supported", "diagnosis_claims": "supported", "rationale": "No narratives or diagnoses proposed."},
        }

    def run_review(self, review=None, grading=None):
        replies = [{"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []},
                   grading or self.grading, self.review if review is None else review]
        with patch.object(llm, "_get_client", side_effect=AssertionError("No live model calls")), \
             patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=replies) as provider, patch.object(store, "log_assessment_stage"):
            result = assess(self.snapshot)
        self.assertEqual(provider.call_count, 3)
        request = json.loads(provider.call_args_list[-1].args[0][1]["content"])
        self.assertEqual(set(request["output_schema"]["properties"]["criterion_reviews"]["properties"]), set(self.release.criteria))
        self.assertLessEqual(len(json.dumps(provider.call_args_list[-1].args[0], ensure_ascii=False).encode()), 48000)
        return result

    def test_generation_requires_an_explicit_bounded_decision_for_every_criterion(self):
        schema = output_schema(CriterionReview.model_json_schema(), "review", self.release, self.turns, True)
        self.assertNotIn("verdict", schema["properties"])
        self.assertNotIn("reason_codes", schema["properties"])
        self.assertEqual(schema["properties"]["criterion_reviews"]["required"], list(self.release.criteria))
        self.assertEqual(schema["$defs"]["CriterionDecision"]["properties"]["rationale"]["maxLength"], 160)

    def test_saved_record_cards_do_not_reintroduce_legacy_absence_abstentions(self):
        self.assertIn("scores zero", self.release.criteria["synthesis"].abstain_when)
        for card in self.release.criteria.values():
            self.assertNotIn("excerpt", card.abstain_when)
            self.assertNotIn("missing speech requires abstention", card.applicability)
        legacy = copy.deepcopy(self.snapshot)
        legacy["transcript_policy"] = "verified"
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
            verified = prepare(legacy, "chest_discomfort")
        self.assertIn("For an excerpt", verified["release"]["criteria"]["opening"]["abstain_when"])

    def test_a_supported_zero_is_published_instead_of_treated_as_a_processing_failure(self):
        result = self.run_review()
        self.assertEqual(result["status"], "assessed")
        self.assertEqual(result["grading"]["percentage"], 0)
        self.assertEqual(len(result["criterion_reviews"]), len(self.release.criteria))

    def test_one_disputed_criterion_does_not_erase_independently_reviewed_sections(self):
        self.review["criterion_reviews"]["clear_language"] = {
            "decision": "withhold", "rationale": "The saved wording does not establish the proposed jargon barrier.",
        }
        result = self.run_review()
        sections = {section["id"]: section for section in result["grading"]["sections"]}
        self.assertEqual(sections["history"]["percentage"], 0)
        self.assertEqual(sections["closure"]["percentage"], 0)
        self.assertIsNone(sections["communication"]["percentage"])
        self.assertIsNone(result["grading"]["percentage"])
        self.assertIn("jargon barrier", result["criteria"]["clear_language"]["rationale"])

    def test_a_grounded_correction_is_revalidated_and_used_in_the_weighted_grade(self):
        self.review["criterion_reviews"]["clear_language"]["decision"] = "correct"
        self.review["corrections"]["clear_language"] = {**self.grading["criteria"]["clear_language"], "score": 2,
                                                       "rationale": "No unexplained technical terms occur in these saved words."}
        result = self.run_review()
        self.assertEqual(result["grading"]["criterion_percentages"]["clear_language"], 100)
        self.assertEqual(result["grading"]["percentage"], 6)

    def test_a_fabricated_correction_is_contained_without_publishing_it(self):
        self.review["criterion_reviews"]["clear_language"]["decision"] = "correct"
        self.review["corrections"]["clear_language"] = {**self.grading["criteria"]["clear_language"], "score": 2,
                                                       "student_evidence": [{"turn_id": 49, "quote": "Invented words"}]}
        result = self.run_review()
        self.assertIsNone(result["grading"]["criterion_percentages"]["clear_language"])
        self.assertEqual(result["grading"]["criterion_percentages"]["clinical_timing"], 0)
        self.assertIsNone(result["grading"]["percentage"])
        self.assertTrue(result["validation_adjustments"])

    def test_missing_decisions_unknown_keys_and_inconsistent_corrections_fail_closed(self):
        variants = []
        missing = copy.deepcopy(self.review)
        del missing["criterion_reviews"]["synthesis"]
        variants.append(missing)
        unknown = copy.deepcopy(self.review)
        unknown["criterion_reviews"]["invented"] = unknown["criterion_reviews"]["opening"]
        variants.append(unknown)
        inconsistent = copy.deepcopy(self.review)
        inconsistent["criterion_reviews"]["synthesis"]["decision"] = "correct"
        variants.append(inconsistent)
        for review in variants:
            with self.subTest(review=review):
                result = self.run_review(review)
                self.assertIsNone(result["grading"]["percentage"])
                self.assertEqual(result["validation_failure"]["stage"], "review")

    def test_legacy_rejection_with_zero_corrections_is_never_reinterpreted_as_approval(self):
        result = self.run_review({"verdict": "needs_review", "reason_codes": ["unsupported_evidence"], "corrections": {}})
        self.assertEqual(result["reason_codes"], ["review_flagged", "unsupported_evidence"])
        self.assertIsNone(result["grading"]["percentage"])
        self.assertTrue(all(section["percentage"] is None for section in result["grading"]["sections"]))

    def test_unapproved_feedback_can_be_removed_without_erasing_approved_criteria(self):
        grading = copy.deepcopy(self.grading)
        grading["actions"] = [{"criterion": "opening", "text": "An independently checked feedback item.",
                               "evidence": [{"turn_id": 49, "quote": "This is Hello."}]}]
        self.review["content_review"]["feedback"] = "withhold"
        result = self.run_review(grading=grading)
        self.assertEqual(result["actions"], [])
        self.assertEqual(result["grading"]["percentage"], 0)

    def test_generation_couples_each_replacement_to_a_correct_decision(self):
        schema = output_schema(CriterionReview.model_json_schema(), "review", self.release, self.turns, True)
        self.assertNotIn("corrections", schema["properties"])
        branches = schema["properties"]["criterion_reviews"]["properties"]["clear_language"]["anyOf"]
        choices = [schema["$defs"][branch["$ref"].split("/")[-1]] for branch in branches]
        ordinary, corrected = choices
        self.assertEqual(ordinary["properties"]["decision"]["enum"], ["accept", "withhold"])
        self.assertNotIn("correction", ordinary["properties"])
        self.assertFalse(ordinary["additionalProperties"])
        self.assertEqual(corrected["properties"]["decision"]["enum"], ["correct"])
        self.assertIn("correction", corrected["required"])

    def test_linked_wire_correction_is_decoded_without_rewriting_any_judgment_or_quote(self):
        wire = copy.deepcopy(self.review)
        del wire["corrections"]
        correction = {**self.grading["criteria"]["clear_language"], "score": 2}
        wire["criterion_reviews"]["clear_language"] = {
            "decision": "correct", "rationale": "The saved wording has no jargon.", "correction": correction,
        }
        result = self.run_review(wire)
        self.assertEqual(result["criteria"]["clear_language"]["evidence"], correction["student_evidence"])
        self.assertEqual(result["grading"]["percentage"], 6)

    def test_conflicting_wire_decisions_and_ambiguous_formats_are_not_repaired(self):
        for decision, parallel in (("accept", False), ("withhold", False), ("correct", True)):
            wire = {"criterion_reviews": {"opening": {
                "decision": decision, "rationale": "Invalid protocol case.", "correction": self.grading["criteria"]["opening"],
            }}}
            if parallel:
                wire["corrections"] = {}
            with self.subTest(decision=decision, parallel=parallel), self.assertRaises(ValueError):
                decode_output("review", wire)

    def test_actual_parallel_map_failure_is_preserved_and_cannot_receive_an_inferred_approval(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/two_turn_review_contract.json"
        recording = json.loads(path.read_text(encoding="utf-8"))
        decoded = decode_output("review", recording["review_output"])
        with self.assertRaisesRegex(ValueError, "corrections must match"):
            resolve_criterion_review(decoded, self.release)

    def test_only_the_obsolete_review_contract_can_reuse_the_completed_prefix(self):
        trace = []
        broken = copy.deepcopy(self.review)
        broken["corrections"]["opening"] = self.grading["criteria"]["opening"]
        replies = [{"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}, self.grading, broken]
        def remember(sid, stage, output, *, messages):
            trace.append({"stage": stage, "output": output, "messages": messages})
        with patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=replies), patch.object(store, "log_assessment_stage", side_effect=remember):
            report = assess(self.snapshot)
        source = {"snapshot": self.snapshot, "report": report}
        # The saved response failed under the old parallel-map generation schema.
        archived = json.loads(trace[-1]["messages"][1]["content"])
        archived["output_schema"]["properties"]["corrections"] = {}
        trace[-1]["messages"][1]["content"] = json.dumps(archived)
        with patch.object(store, "get_lab_run", return_value=source), patch.object(store, "get_assessment_trace", return_value=trace):
            plan = retry_prefix("offline-old-contract")
            self.assertIsNotNone(plan)
            self.assertEqual(len(plan[1]), 2)
            self.assertEqual(plan[2], "review")
            source["report"] = {"reason_codes": ["review_flagged", "unsupported_evidence"]}
            self.assertIsNone(retry_prefix("offline-semantic-rejection"))

        with patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", return_value=self.review) as reviewer, patch.object(store, "log_assessment_stage"):
            retried = assess(self.snapshot, cached_stages=plan[1])
        self.assertEqual(reviewer.call_count, 1)
        self.assertEqual(retried["grading"]["percentage"], 0)


if __name__ == "__main__":
    unittest.main()
