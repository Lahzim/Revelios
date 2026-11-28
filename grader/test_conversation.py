"""Automatic feedback remains source-bound without fabricating case truth or human approval."""
import copy
import unittest
from unittest.mock import patch

from grader.assessment import Citation, Findings, assess, validate
from grader.conversation import build_context, prepare
from grader.test_pipeline import station


class AutomaticConversation(unittest.TestCase):
    def input(self, profile="general"):
        original = station()
        original.pop("release")
        original.update(case_id=None, case_version=None, persona_id=None, persona_version=None,
                        transcript_complete=None, assessment_profile=profile,
                        persona_context={"axes": {"talkativeness": "brief initially"}})
        for turn in original["turns"]:
            turn["t"] = None
        return original

    def test_general_context_requires_no_case_or_human_approval(self):
        context = build_context(self.input())
        self.assertIsNone(context.approver)
        self.assertEqual(context.assessment_scope, "conversation")
        self.assertEqual(context.facts_and_disclosure, [])
        self.assertEqual(context.persona_context["axes"]["talkativeness"], "brief initially")
        self.assertTrue(all(source.validation_status == "source_verified" for source in context.sources.values()))

    def test_clinical_targets_are_explicit_and_never_patient_facts(self):
        general = build_context(self.input())
        clinical = build_context(self.input("suspected_heart_attack"))
        self.assertNotIn("clinical_breathlessness", general.criteria)
        self.assertIn("clinical_breathlessness", clinical.criteria)
        self.assertEqual(clinical.facts_and_disclosure, [])
        self.assertEqual(clinical.reference_context["nhlbi_heart_attack"].kind, "clinical")

    def test_missing_timestamps_do_not_block_observed_communication(self):
        snapshot = self.input()
        context = build_context(snapshot)
        replies = [
            {"integrity_flags": [], "available_fact_indices": []},
            {"criteria": {key: {
                "status": "rated" if key == "opening" else "unable_to_assess",
                "score": 2 if key == "opening" else None,
                "rationale": "Observed opening" if key == "opening" else "Insufficient context",
                "question_turn_id": None,
                "evidence": [{"turn_id": 4, "quote": "Where shall we start?"}] if key == "opening" else [],
            } for key in context.criteria}, "integrity_flags": [], "strengths": [], "actions": []},
            {"verdict": "supported", "reason_codes": []},
        ]
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", side_effect=replies) as provider, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(snapshot)
        self.assertEqual(provider.call_count, 3)
        self.assertEqual(report["criteria"]["opening"]["score"], 2)
        self.assertEqual(report["case_consistency"], "unverified")

    def test_diagnosis_label_cannot_get_full_reasoning_credit(self):
        context = build_context(self.input("suspected_heart_attack"))
        findings = Findings(
            criteria={key: dict(status="unable_to_assess", score=None, rationale="No evidence",
                                question_turn_id=None, evidence=[]) for key in context.criteria},
            integrity_flags=[], strengths=[], actions=[],
        )
        findings.criteria["clinical_reasoning"].status = "rated"
        findings.criteria["clinical_reasoning"].score = 2
        findings.criteria["clinical_reasoning"].evidence = [
            Citation(turn_id=4, quote="Where shall we start?")]
        # Validate the structured shape before exercising the semantic guard.
        findings = Findings.model_validate(findings.model_dump())
        with self.assertRaisesRegex(ValueError, "diagnosis label"):
            validate(findings, context, self.input()["turns"])

    def test_later_evidence_cannot_support_an_earlier_diagnosis(self):
        context = build_context(self.input("suspected_heart_attack"))
        data = {
            "criteria": {key: dict(status="unable_to_assess", score=None, rationale="No evidence",
                                   question_turn_id=None, evidence=[]) for key in context.criteria},
            "integrity_flags": [], "strengths": [], "actions": [],
            "diagnosis_claims": [{"turn_id": 4, "quote": "Where shall we start?",
                "interpretation": "supported_hypothesis", "prior_evidence": [{"turn_id": 2, "quote": "I am unsure."}],
                "source_ids": ["nhs_heart_attack"], "rationale": "Test chronology"}],
        }
        with self.assertRaisesRegex(ValueError, "precede"):
            validate(Findings.model_validate(data), context, self.input()["turns"])

    def test_prepare_does_not_replace_a_pinned_case_release(self):
        snapshot = copy.deepcopy(self.input())
        snapshot["assessment_release_sha256"] = "a" * 64
        with self.assertRaises(ValueError):
            prepare(snapshot, "general")
