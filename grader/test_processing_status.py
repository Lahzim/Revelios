"""Processing state never implies that a valid student grade exists. No live providers."""

import os
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from engine import core
from grader.status import processing_status


class ProcessingStatus(unittest.TestCase):
    def test_saved_input_and_active_processing_are_different_states(self):
        self.assertEqual(processing_status(None, None)["state"], "not_started")
        self.assertEqual(processing_status({}, None)["state"], "stopped")
        active = processing_status({}, None, ["integrity"], active=True)
        self.assertEqual(active["state"], "running")
        self.assertEqual(active["stage"], "grading")
        self.assertFalse(active["terminal"])
        self.assertEqual(active["completed_stages"], ["integrity"])

    def test_rejected_scores_are_a_finished_assessment_not_a_student_failure(self):
        report = {"status": "needs_review", "reason_codes": ["review_flagged", "missing_required_closure",
                                                                  "unexplored_patient_concerns"]}
        status = processing_status({}, report, ["integrity", "grading", "review"], grading={"percentage": None})
        self.assertTrue(status["terminal"])
        self.assertEqual(status["state"], "completed")
        self.assertEqual(status["stage"], "review")
        self.assertIn("grades withheld", status["title"])
        self.assertIn("not a student grade", status["message"])
        self.assertEqual(status["reason_codes"], report["reason_codes"])

    def test_a_supported_zero_grade_is_a_completed_assessment(self):
        status = processing_status({}, {"status": "assessed", "reason_codes": []}, grading={"percentage": 0})
        self.assertEqual(status["title"], "Assessment complete")
        self.assertTrue(status["terminal"])

    def test_polling_is_authorized_read_only_and_matches_completed_feedback(self):
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        with patch.dict(os.environ, MOCK="1"), patch.object(store, "_conn", connection), \
             patch.object(llm, "complete_json", side_effect=AssertionError("Polling cannot call a model")):
            os.environ.pop("MEDLEARN_STUDENT_TOKENS", None)
            with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
                sid = client.post("/sessions", json={"mode": "text"}).json()["session_id"]
                self.addCleanup(core._SESSIONS.pop, sid, None)
                path = f"/sessions/{sid}/assessment-status"
                self.assertEqual(client.get(path).json()["state"], "not_started")
                self.assertIsNone(store.get_assessment_input(sid))
                self.assertIsNone(store.get_report(sid))
                self.assertEqual(client.get(path, headers={"Host": "untrusted.example"}).status_code, 403)
                self.assertEqual(client.post(f"/sessions/{sid}/end", json={}).status_code, 200)
                status = client.get(path).json()
                self.assertTrue(status["terminal"])
                self.assertEqual(status["title"], "Demonstration complete")
                self.assertEqual(client.get(f"/sessions/{sid}/debrief").json()["processing"], status)
