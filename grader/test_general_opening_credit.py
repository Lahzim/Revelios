"""General agenda requests cannot establish specific clinical inquiries. No live inference."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import llm
from db import store
from grader.assessment import Findings, Release, Review, assess, validate
from grader.conversation import prepare
from grader.evidence import is_bare_opening
from grader.output_schema import output_schema


class GeneralOpeningCredit(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/general_opening_clinical_credit.json"
        self.recording = json.loads(path.read_text(encoding="utf-8"))
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
            self.snapshot = prepare({"session_id": "offline-opening-credit", "turns": self.recording["turns"],
                                     "transcript_complete": False, "transcript_policy": "as_recorded",
                                     "persona_context": {"identity": self.recording["persona_identity"]}}, "chest_discomfort")
        self.release = Release.model_validate(self.snapshot["release"])

    def test_actual_broad_question_cannot_generate_or_validate_positive_inquiry_credit(self):
        schema = output_schema(Findings.model_json_schema(), "grading", self.release, self.snapshot["turns"], False)
        fields = schema["properties"]["criteria"]["properties"]
        self.assertEqual(fields["clinical_radiation"], {"$ref": "#/$defs/NoInquiryRating"})
        self.assertEqual(schema["$defs"]["NoInquiryRating"]["properties"]["score"]["enum"], [0])
        criteria = {key: {"status": "unable_to_assess", "score": None, "rationale": "Unit source validation",
                          "question_turn_id": None, "evidence": []} for key in self.release.criteria}
        bad = copy.deepcopy(self.recording["failed_proposals"]["clinical_radiation"])
        bad["question_turn_id"] = None
        bad["evidence"] += bad.pop("student_evidence")
        criteria["clinical_radiation"] = bad
        findings = Findings.model_validate({"criteria": criteria, "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []})
        with self.assertRaisesRegex(ValueError, "General opening alone"):
            validate(findings, self.release, self.snapshot["turns"])

    def test_unknown_or_specific_language_is_not_classified_as_a_bare_opening(self):
        for text in ("Hello?", "Hi, nice to meet you, Robert Hayes. Why don't you tell me what's wrong?",
                     "Why don't we start by telling me what's bothering you?"):
            self.assertTrue(is_bare_opening(text, "Robert Hayes"), text)
        for text in ("What's wrong? How long does it last?", "Hi. Does it spread anywhere?",
                     "Tell me what's wrong with your left arm.", "¿Desde cuándo?", "How are you feeling when it happens?"):
            self.assertFalse(is_bare_opening(text, "Robert Hayes"), text)

    def test_complete_ratings_do_not_become_incomplete_because_the_interview_was_short(self):
        ratings = {key: {"status": "rated", "score": 0} for key in self.release.criteria}
        schema = output_schema(Review.model_json_schema(), "review", self.release, self.snapshot["turns"], False,
                               graded_criteria=ratings)
        reasons = schema["properties"]["reason_codes"]["items"]["enum"]
        self.assertNotIn("incomplete_assessment", reasons)
        self.assertIn("unsupported_evidence", reasons)
        self.assertIn("needs_review", schema["properties"]["verdict"]["enum"])
        ratings["clinical_timing"] = {"status": "unable_to_assess", "score": None}
        schema = output_schema(Review.model_json_schema(), "review", self.release, self.snapshot["turns"], False,
                               graded_criteria=ratings)
        self.assertIn("incomplete_assessment", schema["properties"]["reason_codes"]["items"]["enum"])

    def test_zero_protocol_scores_can_publish_without_changing_recording_completeness(self):
        seen = []
        citation = {"turn_id": 46, "quote": self.snapshot["turns"][2]["text"]}
        def provider(messages, **kwargs):
            seen.append(json.loads(messages[1]["content"]))
            if len(seen) == 1:
                return {"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}
            if len(seen) == 2:
                return {"criteria": {key: {"status": "rated", "score": 0, "rationale": "Protocol score, not a clinical reference grade.",
                                          "student_evidence": [citation], "evidence": []} for key in self.release.criteria},
                        "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
            return {"verdict": "supported", "reason_codes": []}
        with patch.object(llm, "_get_client", side_effect=AssertionError("No live model")), \
             patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=provider), patch.object(store, "log_assessment_stage"):
            report = assess(self.snapshot)
        self.assertEqual(len(seen), 3)
        self.assertEqual(report["grading"]["percentage"], 0)
        self.assertFalse(self.snapshot["transcript_complete"])
