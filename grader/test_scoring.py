"""Offline arithmetic and publication-boundary tests. No model calls."""

import copy
import unittest
from unittest.mock import patch

from grader.assessment import assess, capture, fingerprint
from grader.conversation import prepare
from grader.scoring import grading_policy, summarize
from grader.test_pipeline import station


def assessment_fixture(communication=2, history=2, closure=2):
    snapshot = station()
    card = snapshot["release"]["criteria"]["opening"]
    snapshot["release"]["criteria"] = {key: copy.deepcopy(card) for key in (
        "opening", "clarification", "patient_perspective", "clear_language",
        "clinical_characterization", "clinical_timing", "clinical_radiation",
        "clinical_triggers_relief", "clinical_associated_symptoms", "clinical_relevant_history", "synthesis",
    )}
    snapshot["grading_policy"] = grading_policy(snapshot["release"]["criteria"])
    report = {
        "session_id": snapshot["session_id"], "status": "assessed", "mock": False, "reason_codes": [],
        "review": {"verdict": "supported", "reason_codes": []}, "integrity_flags": [], "strengths": [], "actions": [],
        "criteria": {
            key: {"status": "rated", "score": closure if key == "synthesis" else
                  history if key.startswith("clinical_") else communication,
                  "rationale": "Offline publication-boundary artifact", "question_turn_id": 4,
                  "evidence": [{"turn_id": 4, "quote": "Where shall we start?"}]}
            for key in snapshot["release"]["criteria"]
        },
    }
    return snapshot, report


def result(snapshot, report):
    report["input_sha256"] = fingerprint(snapshot)
    return summarize(snapshot, report)


class WeightedGrading(unittest.TestCase):
    def test_closure_is_exactly_sixty_percent_of_final_grade(self):
        grade = result(*assessment_fixture(communication=0, history=0, closure=2))
        self.assertEqual(grade["percentage"], 60)
        self.assertEqual([s["percentage"] for s in grade["sections"]], [0, 0, 100])
        self.assertEqual([s["weight"] for s in grade["sections"]], [15, 25, 60])

    def test_communication_and_history_have_fixed_weights(self):
        self.assertEqual(result(*assessment_fixture(2, 0, 0))["percentage"], 15)
        self.assertEqual(result(*assessment_fixture(0, 2, 0))["percentage"], 25)
        self.assertEqual(result(*assessment_fixture(2, 2, 1))["percentage"], 70)

    def test_zero_and_perfect_scores_are_real_numbers(self):
        self.assertEqual(result(*assessment_fixture(0, 0, 0))["percentage"], 0)
        self.assertEqual(result(*assessment_fixture())["percentage"], 100)

    def test_one_missing_history_criterion_does_not_redistribute_its_weight(self):
        snapshot, report = assessment_fixture()
        report["criteria"]["clinical_timing"].update(status="unable_to_assess", score=None, evidence=[], question_turn_id=None)
        report["status"] = "needs_review"
        report["reason_codes"] = ["insufficient_or_compromised_evidence"]
        grade = result(snapshot, report)
        self.assertIsNone(grade["percentage"])
        self.assertIsNone(grade["sections"][1]["percentage"])
        self.assertEqual(grade["sections"][1]["weight"], 25)
        self.assertEqual(grade["sections"][0]["percentage"], 100)
        self.assertEqual(grade["sections"][2]["percentage"], 100)

    def test_unknown_completion_keeps_observed_criteria_but_withholds_totals(self):
        snapshot, report = assessment_fixture()
        snapshot["transcript_complete"] = None
        grade = result(snapshot, report)
        self.assertIsNone(grade["percentage"])
        self.assertTrue(all(s["percentage"] is None for s in grade["sections"]))
        self.assertEqual(grade["criterion_percentages"]["synthesis"], 100)

    def test_unsafe_or_unreviewed_reports_never_publish_percentages(self):
        mutations = [
            {"mock": True}, {"review": {"verdict": "needs_review"}}, {"review": {}},
            {"validation_failure": {"stage": "grading"}}, {"provider_failure": {"stage": "review"}},
            {"status": "unable_to_assess"}, {"reason_codes": ["review_flagged"]},
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                snapshot, report = assessment_fixture()
                report.update(mutation)
                grade = result(snapshot, report)
                self.assertIsNone(grade["percentage"])
                self.assertEqual(grade["criterion_percentages"], {})

    def test_invalid_evidence_blocks_arithmetic(self):
        snapshot, report = assessment_fixture()
        report["criteria"]["synthesis"]["evidence"][0]["quote"] = "Invented"
        grade = result(snapshot, report)
        self.assertIsNone(grade["percentage"])
        self.assertIn("evidence checks", grade["reason"])

    def test_policy_is_pinned_and_old_reports_are_not_silently_reweighted(self):
        for remove in (False, True):
            with self.subTest(remove=remove):
                snapshot, report = assessment_fixture()
                if remove:
                    snapshot.pop("grading_policy")
                else:
                    snapshot["grading_policy"]["sections"][2]["weight"] = 20
                self.assertIsNone(result(snapshot, report)["percentage"])

    def test_mismatched_input_cannot_be_given_a_total(self):
        snapshot, report = assessment_fixture()
        report["input_sha256"] = "0" * 64
        self.assertIsNone(summarize(snapshot, report)["percentage"])

    def test_valid_na_is_excluded_within_a_section(self):
        snapshot, report = assessment_fixture(communication=1)
        snapshot["release"]["criteria"]["clarification"]["allow_na"] = True
        report["criteria"]["clarification"].update(status="not_applicable", score=None, evidence=[], question_turn_id=None)
        grade = result(snapshot, report)
        self.assertEqual(grade["sections"][0]["applicable_count"], 3)
        self.assertEqual(grade["sections"][0]["not_applicable_count"], 1)
        self.assertEqual(grade["sections"][0]["percentage"], 50)
        self.assertEqual(grade["percentage"], 93)

    def test_absent_section_keeps_final_unavailable_without_reweighting(self):
        snapshot, report = assessment_fixture()
        keys = [key for key in snapshot["release"]["criteria"] if key.startswith("clinical_")]
        for key in keys:
            del snapshot["release"]["criteria"][key]
            del report["criteria"][key]
        snapshot["grading_policy"] = grading_policy(snapshot["release"]["criteria"])
        grade = result(snapshot, report)
        self.assertIsNone(grade["percentage"])
        self.assertEqual(grade["sections"][1]["status"], "not_applicable")
        self.assertEqual(grade["sections"][1]["weight"], 25)

    def test_unknown_criterion_cannot_silently_disappear_from_total(self):
        snapshot, report = assessment_fixture()
        snapshot["release"]["criteria"]["unknown"] = copy.deepcopy(snapshot["release"]["criteria"]["opening"])
        report["criteria"]["unknown"] = copy.deepcopy(report["criteria"]["opening"])
        snapshot["grading_policy"] = grading_policy(snapshot["release"]["criteria"])
        grade = result(snapshot, report)
        self.assertIsNone(grade["percentage"])
        self.assertEqual(grade["unmapped_criteria"], ["unknown"])

    def test_rounds_once_after_weighting_unrounded_sections(self):
        snapshot, report = assessment_fixture(0, 0, 0)
        report["criteria"]["clinical_characterization"]["score"] = 1
        # History = 100/12 = 8.333...%; weighted contribution = 2.0833..., rounded total = 2%.
        grade = result(snapshot, report)
        self.assertEqual(grade["sections"][1]["percentage"], 8)
        self.assertEqual(grade["sections"][1]["contribution"], 2.08)
        self.assertEqual(grade["percentage"], 2)

    def test_preview_and_session_capture_pin_same_weights_without_model_calls(self):
        snapshot = station()
        with patch("grader.assessment.llm.complete_json") as model:
            prepared = prepare({key: value for key, value in snapshot.items() if key != "release"}, "chest_discomfort")
            frozen = capture({"case_id": "test", "persona_id": "test"})
        model.assert_not_called()
        self.assertEqual([s["weight"] for s in prepared["grading_policy"]["sections"]], [15, 25, 60])
        self.assertEqual(prepared["grading_policy"]["version"], frozen["grading_policy"]["version"])

    def test_assessor_report_contains_deterministic_summary(self):
        snapshot, report = assessment_fixture()
        with patch("grader.assessment._assess", return_value={**report, "input_sha256": fingerprint(snapshot)}):
            final = assess(snapshot)
        self.assertEqual(final["grading"]["percentage"], 100)
