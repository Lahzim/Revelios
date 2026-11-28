"""Invalid model proposals are withheld individually while strict evidence checks remain active."""
import copy
import unittest
from unittest.mock import patch

from grader.assessment import Release, assess, contain_invalid_evidence
from grader.test_pipeline import outputs, station


class EvidenceContainment(unittest.TestCase):
    def reviewed_conversation(self, correction, verdict="supported"):
        snapshot = station()
        snapshot["release"]["assessment_scope"] = "conversation"
        replies = outputs()
        replies[-1] = {"verdict": verdict, "reason_codes": [], "corrections": {"opening": correction}}
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", side_effect=replies), \
             patch("grader.assessment.store.log_assessment_stage"):
            return assess(snapshot)

    def test_supported_review_correction_is_validated_and_applied(self):
        correction = outputs()[1]["criteria"]["opening"]
        correction["score"] = 1
        report = self.reviewed_conversation(correction)
        self.assertEqual(report["criteria"]["opening"]["score"], 1)
        self.assertEqual(report["status"], "assessed")

    def test_review_cannot_restore_a_rating_with_fabricated_evidence(self):
        correction = outputs()[1]["criteria"]["opening"]
        correction["evidence"][0]["quote"] = "Fabricated words"
        report = self.reviewed_conversation(correction)
        self.assertIsNone(report["criteria"]["opening"]["score"])
        self.assertEqual(report["validation_adjustments"][-1]["reason"], "invalid citation")

    def test_rejected_review_with_corrections_still_withholds_all_scores(self):
        report = self.reviewed_conversation(outputs()[1]["criteria"]["opening"], "needs_review")
        self.assertEqual(report["reason_codes"], ["review_flagged"])
        self.assertIsNone(report["criteria"]["opening"]["score"])

    def test_bad_rating_and_uncited_action_do_not_erase_valid_criterion(self):
        snapshot = station()
        release = Release.model_validate(snapshot["release"])
        release.criteria["followup"] = release.criteria["opening"].model_copy(deep=True)
        raw = outputs()[1]
        raw["criteria"]["followup"] = copy.deepcopy(raw["criteria"]["opening"])
        raw["criteria"]["followup"]["evidence"][0]["quote"] = "Fabricated words"
        raw["actions"] = [{"criterion": "opening", "text": "Uncited suggestion", "evidence": []}]
        findings, adjustments = contain_invalid_evidence(raw, release, snapshot["turns"], [], False)
        self.assertEqual(findings.criteria["opening"].score, 2)
        self.assertIsNone(findings.criteria["followup"].score)
        self.assertEqual(findings.actions, [])
        self.assertEqual(len(adjustments), 2)

    def test_unknown_completeness_withholds_zero(self):
        snapshot = station()
        raw = outputs()[1]
        raw["criteria"]["opening"]["score"] = 0
        findings, adjustments = contain_invalid_evidence(raw, Release.model_validate(snapshot["release"]),
                                                          snapshot["turns"], [], False)
        self.assertIsNone(findings.criteria["opening"].score)
        self.assertEqual(len(adjustments), 1)

    def test_resume_reuses_exact_prior_outputs_and_calls_only_review(self):
        snapshot = station()
        replies = outputs()
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", side_effect=replies) as first, \
             patch("grader.assessment.store.log_assessment_stage"):
            assess(snapshot)
        cached = [{"stage": stage, "messages": first.call_args_list[index].args[0], "output": replies[index]}
                  for index, stage in enumerate(("integrity", "grading"))]
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", return_value=replies[2]) as review, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(snapshot, cached_stages=cached)
        self.assertEqual(review.call_count, 1)
        self.assertEqual(report["status"], "assessed")
        self.assertTrue(report["stages"][0]["reused"])
        self.assertTrue(report["stages"][1]["reused"])

    def test_changed_request_cannot_reuse_cached_inference(self):
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json") as model:
            report = assess(station(), cached_stages=[{"stage": "integrity", "messages": [], "output": {}}])
        model.assert_not_called()
        self.assertEqual(report["reason_codes"], ["unsupported_assessment"])
