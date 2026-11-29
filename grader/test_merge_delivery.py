"""Keep live delivery guarantees distinct from explicitly imported lab transcripts."""

import copy
import unittest
from unittest.mock import patch

import llm
from grader.assessment import assess
from grader.conversation import prepare
from grader.test_pipeline import station


class MergedDelivery(unittest.TestCase):
    def imported(self):
        snapshot = station()
        snapshot.pop("release")
        snapshot.pop("mode", None)
        for turn in snapshot["turns"]:
            for key in ("source", "delivery_status", "association_status"):
                turn.pop(key, None)
        with patch.dict("os.environ", MOCK="0"), patch.object(llm, "text_model", return_value=("openai", "test-model")):
            return prepare(snapshot, "general")

    def test_imported_text_is_assessed_without_fabricating_delivery_metadata(self):
        snapshot = self.imported()
        original = copy.deepcopy(snapshot)
        replies = [{"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}, {
            "criteria": {key: {"status": "unable_to_assess", "score": None, "rationale": "Offline merge protocol",
                               "question_turn_id": None, "evidence": []} for key in snapshot["release"]["criteria"]},
            "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": [],
        }, {"verdict": "needs_review", "reason_codes": ["offline_merge_protocol"]}]
        with patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=replies) as provider, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(snapshot)
        self.assertEqual(provider.call_count, 3)
        self.assertEqual(report["review"]["verdict"], "needs_review")
        self.assertEqual(snapshot, original)

    def test_live_or_recorded_delivery_stays_unverified_when_metadata_is_missing(self):
        for kind in ("voice", "legacy_record"):
            with self.subTest(kind=kind):
                snapshot = self.imported()
                if kind == "voice":
                    snapshot["mode"] = "voice"
                else:
                    for turn in snapshot["turns"]:
                        turn.update(source=None, delivery_status=None, association_status=None)
                with patch.object(llm, "complete_json") as provider:
                    report = assess(snapshot)
                provider.assert_not_called()
                self.assertIn("unreliable_transcription", report["reason_codes"])
                self.assertTrue(all(rating["score"] is None for rating in report["criteria"].values()))
