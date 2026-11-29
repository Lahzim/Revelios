"""Actual citation-failure regression and generation constraints; no live inference."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import llm
from grader.assessment import Findings, Release, assess, validate
from grader.conversation import PROFILES, prepare
from grader.output_schema import decode_output, output_schema, quotation_choices

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/citation_mismatch.json"


def allowed_pairs(schema, kind):
    """Enumerate literal pairs allowed by the shared anyOf branches."""
    pairs = set()
    for branch in schema["$defs"][kind]["anyOf"]:
        definition = schema["$defs"][branch["$ref"].split("/")[-1]]["properties"]
        for turn_id in definition["turn_id"]["enum"]:
            for quote in definition["quote"]["enum"]:
                pairs.add((turn_id, quote))
    return pairs


class BoundQuotations(unittest.TestCase):
    def setUp(self):
        self.recording = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.snapshot = self.recording["snapshot"]
        self.release = Release.model_validate(self.snapshot["release"])
        self.raw = self.recording["trace"][-1]["output"]
        self.schema = output_schema(Findings.model_json_schema(), "grading", self.release, self.snapshot["turns"], True)

    def test_recorded_cross_turn_quotations_cannot_be_generated(self):
        patient_pairs = allowed_pairs(self.schema, "PatientCitation")
        for key in ("opening", "synthesis"):
            with self.subTest(key=key):
                bad = self.raw["criteria"][key]["evidence"][0]
                self.assertNotIn((bad["turn_id"], bad["quote"]), patient_pairs)
        by_id = {turn["id"]: turn for turn in self.snapshot["turns"]}
        for kind, role in (("StudentCitation", "student"), ("PatientCitation", "patient")):
            for turn_id, quote in allowed_pairs(self.schema, kind):
                self.assertEqual(by_id[turn_id]["role"], role)
                self.assertIn(quote, by_id[turn_id]["text"])
                self.assertTrue(quote.strip())
                self.assertLessEqual(len(quote), 120)
                self.assertNotIn(turn_id, {11, 18, 23})
        opening = next(turn for turn in self.snapshot["turns"] if turn["id"] == 5)
        self.assertIn((5, opening["text"]), allowed_pairs(self.schema, "StudentCitation"))

    def test_the_original_bad_diagnosis_is_rejected_without_repair_or_a_successful_grade(self):
        original = copy.deepcopy(self.recording)
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "gpt-4o-mini")), \
             patch.object(llm, "complete_json", side_effect=[item["output"] for item in self.recording["trace"]]) as provider, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(prepare(copy.deepcopy(self.snapshot), "general"))
        self.assertEqual(provider.call_count, 2)
        self.assertEqual(report["validation_failure"]["issues"][0]["message"], "invalid citation")
        self.assertTrue(all(rating["score"] is None for rating in report["criteria"].values()))
        self.assertEqual(self.recording, original)

    def test_diagnostic_statement_must_use_a_student_pair_and_clinical_support_requires_clinical_sources(self):
        claim = self.schema["$defs"]["DiagnosisClaim"]["properties"]
        self.assertNotIn("turn_id", claim)
        self.assertNotIn("quote", claim)
        self.assertEqual(claim["statement"], {"$ref": "#/$defs/StudentCitation"})
        self.assertNotIn("supported_hypothesis", claim["interpretation"]["enum"])
        bad = self.raw["diagnosis_claims"][0]
        self.assertNotIn((bad["turn_id"], bad["quote"]), allowed_pairs(self.schema, "StudentCitation"))
        clinical = prepare(self.snapshot, "chest_discomfort")
        schema = output_schema(Findings.model_json_schema(), "grading", Release.model_validate(clinical["release"]),
                               clinical["turns"], True)
        self.assertIn("supported_hypothesis", schema["$defs"]["DiagnosisClaim"]["properties"]["interpretation"]["enum"])

    def test_decoding_preserves_the_selected_statement_without_guessing_a_different_turn(self):
        original = self.raw["diagnosis_claims"][0]
        statement = {"turn_id": original["turn_id"], "quote": original["quote"]}
        claim = {key: value for key, value in original.items() if key not in {"turn_id", "quote"}}
        claim["statement"] = statement
        decoded = decode_output("grading", {"diagnosis_claims": [claim]})["diagnosis_claims"][0]
        self.assertEqual(decoded, original)
        self.assertIn("statement", claim)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            decode_output("grading", {"diagnosis_claims": [{**claim, "turn_id": 6}]})
        criteria = {
            key: {"status": "unable_to_assess", "score": None, "rationale": "Offline citation check",
                  "question_turn_id": None, "evidence": []} for key in self.release.criteria
        }
        findings = Findings.model_validate({"criteria": criteria, "integrity_flags": [], "strengths": [],
                                            "actions": [], "diagnosis_claims": [decoded]})
        with self.assertRaisesRegex(ValueError, "invalid citation"):
            validate(findings, self.release, self.snapshot["turns"])

    def test_quotation_splitting_keeps_exact_source_text_and_always_terminates(self):
        for text in ("Simple question?", "word " * 200, "x" * 1000, "\n\t  ", "I don’t know."):
            with self.subTest(text=text[:15]):
                quotes = quotation_choices(text)
                self.assertTrue(all(quote in text and 0 < len(quote) <= 120 for quote in quotes))
                self.assertEqual(len(quotes), len(set(quotes)))
        with self.assertRaises(ValueError):
            quotation_choices("text", 0)

    def test_all_profiles_fit_the_existing_request_limit_with_full_audit_data(self):
        for profile in PROFILES:
            with self.subTest(profile=profile):
                with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "gpt-4o-mini")):
                    snapshot = prepare(self.snapshot, profile)
                ungraded = {"criteria": {
                    key: {"status": "unable_to_assess", "score": None, "rationale": "Offline request-budget check",
                          "question_turn_id": None, "evidence": []} for key in snapshot["release"]["criteria"]
                }, "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
                replies = [self.recording["trace"][0]["output"], ungraded,
                           {"verdict": "needs_review", "reason_codes": ["offline_request_budget"]}]
                with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "gpt-4o-mini")), \
                     patch.object(llm, "complete_json", side_effect=replies) as provider, \
                     patch("grader.assessment.store.log_assessment_stage"):
                    report = assess(snapshot)
                self.assertEqual(provider.call_count, 3, report.get("context_failure"))
                self.assertEqual(report["review"]["verdict"], "needs_review")
                for call in provider.call_args_list:
                    self.assertLessEqual(len(json.dumps(call.args[0], ensure_ascii=False, separators=(",", ":")).encode()), 48000)
