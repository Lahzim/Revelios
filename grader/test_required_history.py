"""Required inquiry vs unavailable evidence; offline protocol and arithmetic checks only."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import llm
from grader.assessment import Findings, Release, Review, assess, fingerprint
from grader.conversation import prepare
from grader.output_schema import output_schema
from grader.scoring import summarize
from grader.test_scoring import assessment_fixture

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/omitted_history.json"


class RequiredHistory(unittest.TestCase):
    def setUp(self):
        self.recording = json.loads(FIXTURE.read_text(encoding="utf-8"))
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "gpt-4o-mini")):
            self.snapshot = prepare(self.recording["snapshot"], "chest_discomfort")
        self.release = Release.model_validate(self.snapshot["release"])

    def schema(self, complete=True, turns=None, stage="grading", flags=None, release=None):
        artifact = Findings if stage == "grading" else Review
        return output_schema(artifact.model_json_schema(), stage, release or self.release,
                             turns if turns is not None else self.snapshot["turns"], complete, flags)

    def test_complete_reliable_student_scope_requires_ratings_including_zero_for_omissions(self):
        history = [key for key in self.release.criteria if key.startswith("clinical_")]
        self.assertEqual(len(history), 6)
        for stage in ("grading", "review"):
            with self.subTest(stage=stage):
                schema = self.schema(stage=stage)
                choices = schema["$defs"]["RequiredRating"]["anyOf"]
                self.assertEqual(len(choices), 1)
                self.assertEqual(choices[0]["properties"]["status"]["enum"], ["rated"])
                self.assertEqual(choices[0]["properties"]["score"]["enum"], [0, 1, 2])
                for key in history:
                    fields = schema["properties"]["criteria" if stage == "grading" else "corrections"]["properties"]
                    reference = fields[key] if stage == "grading" else fields[key]["anyOf"][0]
                    self.assertEqual(reference, {"$ref": "#/$defs/RequiredRating"})

    def test_patient_only_unverified_turns_do_not_prevent_assessing_student_inquiry(self):
        # Since 91f7d3f every turn carries a quality label ("not_provided" for ordinary turns).
        unverified = [turn for turn in self.snapshot["turns"]
                      if turn.get("transcription_quality") == "interrupted_or_unverified"]
        self.assertTrue(unverified)
        self.assertTrue(all(turn["role"] == "patient" for turn in unverified))
        choices = self.schema()["$defs"]["RequiredRating"]["anyOf"]
        self.assertEqual([choice["properties"]["status"]["enum"] for choice in choices], [["rated"]])

    def test_excerpt_or_unreliable_student_speech_still_allows_abstention(self):
        turns = copy.deepcopy(self.snapshot["turns"])
        next(turn for turn in turns if turn["role"] == "student")["transcription_quality"] = "inaudible"
        for schema in (self.schema(complete=False), self.schema(turns=turns)):
            statuses = [choice["properties"]["status"]["enum"] for choice in schema["$defs"]["RequiredRating"]["anyOf"]]
            self.assertIn(["unable_to_assess"], statuses)
        excerpt = self.schema(complete=False)
        self.assertEqual(excerpt["$defs"]["RequiredRating"]["anyOf"][0]["properties"]["score"]["enum"], [1, 2])

    def test_genuine_compromise_still_withholds_an_affected_history_criterion(self):
        schema = self.schema(flags=[{"affected": ["clinical_radiation"]}])
        self.assertEqual(schema["properties"]["criteria"]["properties"]["clinical_radiation"],
                         {"$ref": "#/$defs/WithheldRating"})
        self.assertEqual(schema["$defs"]["WithheldRating"]["properties"]["status"]["enum"], ["unable_to_assess"])

    def test_review_gets_evidence_and_anchors_without_scorer_rationales(self):
        replies = [item["output"] for item in self.recording["trace"]]
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "gpt-4o-mini")), \
             patch.object(llm, "complete_json", side_effect=replies) as provider, \
             patch("grader.assessment.store.log_assessment_stage"):
            assess(self.snapshot)
        self.assertEqual(provider.call_count, 3)
        reviewer = json.loads(provider.call_args_list[-1].args[0][1]["content"])
        observed = reviewer["findings"]["criteria"]["clinical_timing"]
        original = replies[1]["criteria"]["clinical_timing"]
        self.assertNotEqual(observed["rationale"], original["rationale"])
        self.assertEqual(observed["score"], original["score"])
        # Canonical findings put the student's question first, then the patient's answer (case ratings need
        # student quotations in evidence); the quotes themselves are passed on unchanged.
        self.assertEqual(observed["evidence"], original["student_evidence"] + original["evidence"])
        self.assertIn("clinical_timing", reviewer["station"]["criteria"])
        self.assertEqual(reviewer["transcript_complete"], True)

    def test_zero_history_scores_produce_a_zero_section_rather_than_an_unavailable_section(self):
        # Nonmedical arithmetic fixture. This is not a grade assigned to David.
        snapshot, report = assessment_fixture(history=0)
        report["input_sha256"] = fingerprint(snapshot)
        grade = summarize(snapshot, report)
        history = next(section for section in grade["sections"] if section["id"] == "history")
        self.assertEqual(history["status"], "available")
        self.assertEqual(history["rated_count"], history["applicable_count"])
        self.assertEqual(history["percentage"], 0)
        self.assertEqual(grade["percentage"], 75)

    def test_the_saved_failed_assessment_is_not_converted_into_a_new_grade(self):
        original = copy.deepcopy(self.recording)
        grade = summarize(self.recording["snapshot"], self.recording["report"])
        history = next(section for section in grade["sections"] if section["id"] == "history")
        self.assertEqual(history["rated_count"], 3)
        self.assertIsNone(history["percentage"])
        self.assertIsNone(grade["percentage"])
        self.assertEqual(self.recording, original)
