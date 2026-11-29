"""Offline regression tests for orchestration. Provider outputs are test doubles."""
import copy
import unittest
from unittest.mock import patch

from grader.assessment import Release, assess, fingerprint


def station():
    """Nonmedical metadata used exclusively to exercise the execution protocol."""
    source = dict(version="test", locator="test", rights="test", rationale="test", approver="test",
                  kind="communication", validation_status="approved")
    card = dict(scope="Opening", observable="Invite an account", applicability="Opening",
                abstain_when="Missing audio", allow_na=False, anchors=["Absent", "Partial", "Present"],
                source_ids=["test"])
    release = Release(
        case_id="test", case_version="1", persona_id="test", persona_version="1",
        rubric_version="test", source_version="test", prompt_version="test", approver="test",
        calibration_record="Unit test only", objective="Open the conversation", learner_level="test",
        symptom="Outside scope of this test", facts_and_disclosure=["No clinical facts in this unit test"],
        communication_traits="Reserved", sources={"test": source}, criteria={"opening": card},
        assessor_prompt="Apply the supplied anchors and output schema.",
    )
    return dict(session_id="test", case_id="test", case_version="1", persona_id="test", persona_version="1",
                release=release.model_dump(), protocol="bedside-assessment-2", mock=False,
                provider="openai", model="test-model", transcript_complete=True,
                turns=[dict(id=4, idx=1, role="student", text="Where shall we start?", t="2026-11-28 10:00:00",
                            source="typed", delivery_status="final", association_status="matched"),
                       dict(id=2, idx=1, role="patient", text="I am unsure.", t="2026-11-28 10:00:01",
                            source="typed", delivery_status="final", association_status="matched")])


def outputs():
    return [
        {"integrity_flags": [], "available_fact_indices": []},
        {"criteria": {"opening": {"status": "rated", "score": 2, "rationale": "Invited an account.",
                                 "question_turn_id": 4,
                                 "evidence": [{"turn_id": 4, "quote": "Where shall we start?"}]}},
         "integrity_flags": [], "strengths": [], "actions": []},
        {"verdict": "supported", "reason_codes": []},
    ]


class AssessmentPipeline(unittest.TestCase):
    def run_case(self, snapshot, results):
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", side_effect=results) as provider, \
             patch("grader.assessment.store.log_assessment_stage") as audit:
            report = assess(snapshot)
        return report, provider, audit

    def test_three_stages_preserve_the_full_transcript(self):
        snapshot = station()
        report, provider, audit = self.run_case(snapshot, outputs())
        self.assertEqual(report["status"], "assessed")
        self.assertEqual(provider.call_count, 3)
        self.assertEqual(audit.call_count, 3)
        self.assertEqual(report["input_sha256"], fingerprint(snapshot))
        self.assertEqual([s["stage"] for s in report["stages"]], ["integrity", "grading", "review"])
        for args in provider.call_args_list:
            for turn in snapshot["turns"]:
                self.assertIn(turn["text"], args.args[0][1]["content"])

    def test_review_disagreement_withholds_scores(self):
        replies = outputs()
        replies[-1] = {"verdict": "needs_review", "reason_codes": ["anchor_mismatch"]}
        report, _, _ = self.run_case(station(), replies)
        self.assertEqual(report["status"], "needs_review")
        self.assertIsNone(report["criteria"]["opening"]["score"])

    def test_integrity_flag_cannot_be_erased_by_scorer(self):
        replies = outputs()
        replies[0]["integrity_flags"] = [
            {"reason": "disclosure_failure", "affected": ["opening"],
             "evidence": [{"turn_id": 2, "quote": "I am unsure."}]}]
        report, provider, _ = self.run_case(station(), replies)
        self.assertEqual(report["status"], "needs_review")
        self.assertEqual(provider.call_count, 2)
        self.assertIsNone(report["criteria"]["opening"]["score"])
        self.assertEqual(len(report["integrity_flags"]), 1)

    def test_duplicate_ids_and_release_mismatch_fail_before_model(self):
        original = station()
        duplicate = copy.deepcopy(original)
        duplicate["turns"][1]["id"] = 4
        mismatch = copy.deepcopy(original)
        mismatch["case_version"] = "2"
        for snapshot in (duplicate, mismatch):
            with self.subTest(snapshot=snapshot):
                report, provider, _ = self.run_case(snapshot, [])
                self.assertEqual(report["status"], "unable_to_assess")
                provider.assert_not_called()

    def test_later_evidence_is_rejected_by_position(self):
        replies = outputs()
        # Patient ID 2 follows question ID 4, despite its smaller numeric value.
        replies[1]["criteria"]["opening"]["evidence"].append({"turn_id": 2, "quote": "I am unsure."})
        report, provider, _ = self.run_case(station(), replies)
        self.assertEqual(report["status"], "needs_review")
        self.assertEqual(provider.call_count, 2)

    def test_context_limit_preserves_all_turns_and_avoids_calls(self):
        snapshot = station()
        from grader.assessment import CONTEXT_LIMIT_BYTES
        snapshot["turns"][0]["text"] = "a" * (CONTEXT_LIMIT_BYTES + 2000)
        report, provider, _ = self.run_case(snapshot, [])
        self.assertEqual(report["reason_codes"], ["context_limit"])
        provider.assert_not_called()

    def test_provider_failure_is_retryable(self):
        report, _, _ = self.run_case(station(), RuntimeError("temporary"))
        self.assertEqual(report["reason_codes"], ["provider_unavailable"])
        self.assertIsNone(report["criteria"]["opening"]["score"])
