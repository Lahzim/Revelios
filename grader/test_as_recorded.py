"""As-recorded evidence plumbing, not clinical gold scores. Provider access is forbidden."""

import copy
import json
import unittest
from unittest.mock import patch

import llm
from db import store
from grader.assessment import Findings, Release, assess, validate
from grader.conversation import prepare
from grader.evidence import grading_transcript
from grader.output_schema import output_schema
from grader.test_pipeline import station


class AsRecorded(unittest.TestCase):
    def snapshot(self):
        snapshot = station()
        snapshot.pop("release")
        snapshot.update(transcript_policy="as_recorded", transcript_complete=False, mode="voice")
        snapshot["turns"][0].update(idx=None, association_status="unmatched", transcription_quality="inaudible")
        snapshot["turns"][1].update(delivery_status="interrupted", transcription_quality="interrupted_or_unverified")
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
            return prepare(snapshot, "chest_discomfort")

    def test_every_word_reaches_all_stages_and_percentages_describe_the_saved_record(self):
        snapshot = self.snapshot()
        untouched = copy.deepcopy(snapshot)
        requests = []

        def provider(messages, **kwargs):
            request = json.loads(messages[1]["content"])
            requests.append(request)
            self.assertEqual(request["transcript"], snapshot["turns"])
            self.assertFalse(request["transcript_complete"])
            if len(requests) == 1:
                return {"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}
            if len(requests) == 2:
                return {"criteria": {key: {"status": "rated", "score": 0,
                                          "rationale": "Unit data-flow check, not a clinical judgment.",
                                          "question_turn_id": None,
                                          "student_evidence": [{"turn_id": 4, "quote": "Where shall we start?"}],
                                          "evidence": [{"turn_id": 2, "quote": "I am unsure."}]}
                                     for key in snapshot["release"]["criteria"]},
                        "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
            return {"verdict": "supported", "reason_codes": []}

        with patch.object(llm, "_get_client", side_effect=AssertionError("No live models")), \
             patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=provider), \
             patch.object(store, "log_assessment_stage"):
            report = assess(snapshot)
        self.assertEqual(len(requests), 3)
        self.assertEqual(report["status"], "assessed")
        self.assertEqual(report["excluded_turn_ids"], [])
        self.assertEqual(report["grading"]["basis"], "as_recorded")
        self.assertEqual(report["grading"]["percentage"], 0)
        self.assertEqual([s["percentage"] for s in report["grading"]["sections"]], [0, 0, 0])
        self.assertEqual(snapshot, untouched)
        published = store._report_view({"json": json.dumps(report), "snapshot": json.dumps(snapshot)})
        self.assertEqual(published["criteria"], report["criteria"])
        stale = store._report_view({"json": json.dumps(report), "snapshot": json.dumps(snapshot), "assessment_stale": 1})
        self.assertTrue(all(rating["score"] is None for rating in stale["criteria"].values()))

    def test_literal_citations_include_fragments_but_cannot_invent_the_missing_words(self):
        snapshot = self.snapshot()
        release = Release.model_validate(snapshot["release"])
        schema = output_schema(Findings.model_json_schema(), "grading", release, snapshot["turns"], False)
        self.assertEqual(schema["$defs"]["EvidenceTurn2"]["properties"]["quote"]["enum"], ["I am unsure."])
        self.assertEqual(schema["$defs"]["RequiredRating"]["anyOf"][0]["properties"]["score"]["enum"], [0, 1, 2])
        self.assertEqual(schema["$defs"]["Flag"]["properties"]["reason"]["enum"], ["contradiction"])
        # Inquiry criteria get 0: since 3644115 a bare opening cannot earn specific inquiry credit, which
        # is not what this test is about (literal citations).
        from grader.evidence import INQUIRY_CRITERIA
        findings = Findings.model_validate({
            "criteria": {key: {"status": "rated", "score": 0 if key in INQUIRY_CRITERIA else 1,
                               "rationale": "Unit citation contract.",
                               "question_turn_id": None, "evidence": [{"turn_id": 4, "quote": "Where shall we start?"}]}
                         for key in release.criteria},
            "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": [],
        })
        validate(findings, release, snapshot["turns"])
        findings.criteria["opening"].evidence[0].quote = "Where shall we start? Invented missing sentence."
        with self.assertRaisesRegex(ValueError, "invalid citation"):
            validate(findings, release, snapshot["turns"])

    def test_legacy_verified_policy_still_masks_its_explicitly_unreliable_evidence(self):
        turns = self.snapshot()["turns"]
        self.assertEqual(grading_transcript(turns, as_recorded=True), turns)
        self.assertTrue(all(turn.get("excluded_from_assessment") for turn in grading_transcript(turns)))

