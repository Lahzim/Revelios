"""Evidence visibility and conservative attempt comparisons, with offline test artifacts."""
import copy
import os
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from grader.coaching import compare, debrief, retry_target
from grader.test_pipeline import outputs, station


def completed(score=1):
    report = outputs()[1]
    report.update(session_id="test", status="assessed", mock=False, reason_codes=[])
    report["criteria"]["opening"]["score"] = score
    return station(), report


class CoachingEvidence(unittest.TestCase):
    def test_debrief_hides_case_truth_and_has_exact_evidence(self):
        snapshot, report = completed()
        view = debrief(snapshot, report)
        self.assertTrue(view["evidence_validated"])
        self.assertEqual(view["criteria"][0]["evidence"][0]["quote"], snapshot["turns"][0]["text"])
        self.assertNotIn("release", view)
        self.assertNotIn("facts_and_disclosure", view)

    def test_retry_excludes_original_question_and_later_patient_reply(self):
        snapshot, report = completed()
        target = retry_target(snapshot, report, "opening", 4)
        self.assertEqual(target["prefix"], [])
        self.assertEqual(target["original_question"], "Where shall we start?")
        with self.assertRaises(ValueError):
            retry_target(snapshot, report, "opening", 2)

    def test_comparison_describes_observed_anchor_change(self):
        before, earlier = completed(1)
        after, later = completed(2)
        after["session_id"] = "retry"
        result = compare(before, earlier, after, later, "opening")
        self.assertEqual(result["direction"], "higher_anchor")
        self.assertEqual(result["before"]["score"], 1)
        self.assertEqual(result["after"]["score"], 2)

    def test_material_changes_and_unreliable_evidence_block_comparison(self):
        before, earlier = completed()
        after, later = completed()
        after["session_id"] = "retry"
        changed = copy.deepcopy(after)
        changed["release"]["criteria"]["opening"]["anchors"][0] = "Different anchor"
        self.assertEqual(compare(before, earlier, changed, later, "opening")["status"], "unable_to_compare")
        later["criteria"]["opening"].update(status="unable_to_assess", score=None)
        self.assertEqual(compare(before, earlier, after, later, "opening")["status"], "unable_to_compare")

    def test_invalid_quotes_cannot_be_displayed_as_scores(self):
        snapshot, report = completed()
        report["criteria"]["opening"]["evidence"][0]["quote"] = "Invented"
        view = debrief(snapshot, report)
        self.assertIsNone(view["criteria"][0]["score"])
        self.assertFalse(view["evidence_validated"])


class CoachingRoutes(unittest.TestCase):
    def test_only_completed_interviews_expose_the_review(self):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        self.addCleanup(conn.close)
        tokens = '{"student":"test-access-token-12345"}'
        with patch.object(store, "_conn", conn), patch.dict(os.environ, MEDLEARN_STUDENT_TOKENS=tokens), TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
            headers={"X-Medlearn-Token": "test-access-token-12345"},
        ) as client:
            self.assertEqual(client.get("/coach").status_code, 200)
            self.assertEqual(client.get("/coach/assets/coach.js").status_code, 200)
            self.assertEqual(client.get("/coach/assets/unknown.py").status_code, 404)
            store.start_session("stored", "student", "test", "test", "text")
            self.assertEqual(client.get("/sessions/stored/debrief", headers={"X-Medlearn-Token": "wrong"}).status_code, 403)
            self.assertEqual(client.get("/sessions/stored/debrief").status_code, 409)
            snapshot, report = completed()
            for turn in snapshot["turns"]:
                store.log_turn("stored", turn["idx"], turn["role"], turn["text"],
                               source="typed", delivery_status="final", association_status="matched")
            frozen = store.freeze_assessment("stored", {k: v for k, v in snapshot.items() if k != "turns"})
            report["criteria"]["opening"]["question_turn_id"] = frozen["turns"][0]["id"]
            report["criteria"]["opening"]["evidence"][0]["turn_id"] = frozen["turns"][0]["id"]
            store.publish_assessment("stored", report)
            response = client.get("/sessions/stored/debrief")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["criteria"][0]["score"], 1)
            response = client.post("/sessions/stored/reflection", json={"reflection": {"next_question": "Pause first"}})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(client.get("/sessions/stored/debrief").json()["reflection"]["next_question"], "Pause first")
            self.assertEqual(store.get_report("stored"), report)
