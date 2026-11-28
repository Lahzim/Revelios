"""Offline validation cases. The station contains no clinical facts or live model output."""
import unittest
from types import SimpleNamespace

from grader.assessment import Findings, validate


class EvidenceRules(unittest.TestCase):
    def setUp(self):
        self.release = SimpleNamespace(criteria={"opening": SimpleNamespace(allow_na=False)})
        self.turns = [{"id": 3, "role": "student", "text": "Where would you like to start?"},
                      {"id": 7, "role": "patient", "text": "I am unsure."}]
        self.result = Findings.model_validate({
            "criteria": {"opening": {"status": "rated", "score": 2, "rationale": "Invited the patient's account.",
                                     "question_turn_id": 3, "evidence": [{"turn_id": 3, "quote": self.turns[0]["text"]}]}},
            "integrity_flags": [], "strengths": [], "actions": []})

    def test_grounded_question(self):
        validate(self.result, self.release, self.turns)

    def test_invalid_evidence(self):
        rating = self.result.criteria["opening"]
        for turn_id, quote in [(9, "missing"), (3, "fabricated"), (7, "I am unsure.")]:
            with self.subTest(turn_id=turn_id):
                rating.evidence[0].turn_id = turn_id
                rating.evidence[0].quote = quote
                with self.assertRaises(ValueError):
                    validate(self.result, self.release, self.turns)

    def test_patient_only_credit(self):
        rating = self.result.criteria["opening"]
        rating.question_turn_id = None
        rating.evidence[0].turn_id = 7
        rating.evidence[0].quote = self.turns[1]["text"]
        with self.assertRaises(ValueError):
            validate(self.result, self.release, self.turns)

    def test_compromised_rating(self):
        result = self.result.model_dump()
        result["integrity_flags"] = [{"reason": "disclosure_failure", "affected": ["opening"],
                                      "evidence": [{"turn_id": 7, "quote": self.turns[1]["text"]}]}]
        with self.assertRaises(ValueError):
            validate(Findings.model_validate(result), self.release, self.turns)
