"""Replay the actual false flag without live providers or clinical reference grades."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import llm
from db import store
from grader.assessment import Findings, Release, assess, validate
from grader.conversation import prepare
from grader.evidence import separate_unsupported_contradictions
from grader.output_schema import output_schema


class ContradictionWitnesses(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/question_answer_false_contradiction.json"
        self.recording = json.loads(path.read_text(encoding="utf-8"))
        self.turns = self.recording["turns"]
        self.flag = self.recording["original_flag"]
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
            self.snapshot = prepare({"session_id": "offline-contradiction", "turns": self.turns,
                                     "transcript_policy": "as_recorded", "transcript_complete": False}, "chest_discomfort")

    def test_actual_question_answer_flag_is_audited_without_poisoning_history(self):
        original = copy.deepcopy(self.recording)
        accepted, observations = separate_unsupported_contradictions([self.flag], self.turns)
        self.assertEqual(accepted, [])
        self.assertEqual(observations[0]["original_flag"], self.flag)
        self.assertEqual(self.recording, original)
        requests = []

        def provider(messages, **kwargs):
            request = json.loads(messages[1]["content"])
            requests.append(request)
            if len(requests) == 1:
                return {"integrity_flags": [self.flag], "available_fact_indices": [], "unavailable_information": []}
            if len(requests) == 2:
                self.assertEqual(request["integrity"]["integrity_flags"], [])
                for key, ref in request["output_schema"]["properties"]["criteria"]["properties"].items():
                    if key.startswith("clinical_"):
                        self.assertEqual(ref, {"$ref": "#/$defs/RequiredRating"})
                citation = {"turn_id": self.turns[0]["id"], "quote": self.turns[0]["text"]}
                return {"criteria": {key: {"status": "rated", "score": 0, "rationale": "Protocol-only score, not a clinical gold label.",
                                          "question_turn_id": None, "student_evidence": [citation], "evidence": []}
                                     for key in self.snapshot["release"]["criteria"]},
                        "integrity_flags": [self.flag], "strengths": [], "actions": [], "diagnosis_claims": []}
            return {"verdict": "supported", "reason_codes": []}

        with patch.object(llm, "_get_client", side_effect=AssertionError("Live providers forbidden")), \
             patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=provider), patch.object(store, "log_assessment_stage"):
            report = assess(self.snapshot)
        self.assertEqual(len(requests), 3)
        self.assertEqual(report["integrity_flags"], [])
        self.assertEqual(report["integrity_observations"][0]["kind"], "rejected_contradiction_proposal")
        self.assertEqual(report["grading"]["percentage"], 0)

    def test_generation_cannot_substitute_student_questions_for_patient_witnesses(self):
        release = Release.model_validate(self.snapshot["release"])
        schema = output_schema(Findings.model_json_schema(), "grading", release, self.turns, False)
        flag_schema = schema["$defs"]["Flag"]["properties"]["evidence"]
        self.assertEqual(flag_schema["items"], {"$ref": "#/$defs/PatientCitation"})
        self.assertEqual(flag_schema["minItems"], 2)
        self.assertEqual(schema["properties"]["integrity_flags"]["maxItems"], 0)
        findings = Findings.model_validate({
            "criteria": {key: {"status": "unable_to_assess", "score": None, "rationale": "Offline witness check",
                               "question_turn_id": None, "evidence": []} for key in release.criteria},
            "integrity_flags": [self.flag], "strengths": [], "actions": [], "diagnosis_claims": [],
        })
        with self.assertRaisesRegex(ValueError, "two distinct patient statements"):
            validate(findings, release, self.turns)

    def test_distinct_patient_witnesses_still_require_review_and_exact_quotes(self):
        turns = [{"id": 1, "role": "patient", "text": "I arrived by train."},
                 {"id": 2, "role": "patient", "text": "I did not arrive by train."}]
        flag = {"reason": "contradiction", "affected": ["opening"],
                "evidence": [{"turn_id": t["id"], "quote": t["text"]} for t in turns]}
        accepted, observations = separate_unsupported_contradictions([flag], turns)
        self.assertEqual(accepted, [flag])
        self.assertEqual(observations, [])
        repeated = {**flag, "evidence": [flag["evidence"][0], flag["evidence"][0]]}
        self.assertEqual(separate_unsupported_contradictions([repeated], turns)[0], [])
