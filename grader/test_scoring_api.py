"""Offline integration of weighted summaries with the real lab and debrief routes."""

import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from grader.coaching import debrief
from grader.evidence import OMISSION_CRITERIA
from grader.test_pipeline import station
from grader.test_scoring import assessment_fixture, result


class GradingIntegration(unittest.TestCase):
    def test_lab_freezes_policy_and_publishes_computed_percentages(self):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        self.addCleanup(conn.close)
        with patch.object(store, "_conn", conn), TestClient(app) as client, \
             patch.dict("os.environ", MOCK="0"), \
             patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")):
            snapshot = station()
            snapshot.pop("release")
            prepared = client.post("/assessment-lab/preview", json={
                "snapshot": snapshot, "profile": "chest_discomfort",
            }).json()
            self.assertEqual([s["weight"] for s in prepared["prepared"]["grading_policy"]["sections"]], [25, 15, 60])
            self.assertIsNone(prepared["grading"]["percentage"])
            replies = [
                {"integrity_flags": [], "available_fact_indices": []},
                {"criteria": {
                    key: {"status": "rated", "score": 0 if key in OMISSION_CRITERIA else 1,
                          "rationale": "Offline API test artifact", "question_turn_id": None,
                          "evidence": [{"turn_id": 4, "quote": "Where shall we start?"}]}
                    for key in prepared["prepared"]["release"]["criteria"]
                }, "integrity_flags": [], "strengths": [], "actions": []},
                {"verdict": "supported", "reason_codes": []},
            ]
            with patch("grader.assessment.llm.complete_json", side_effect=replies) as model:
                response = client.post(f'/assessment-lab/runs/{prepared["run_id"]}', json={
                    "confirm": True, "runs": 1, "preview_sha256": prepared["preview_sha256"],
                })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(model.call_count, 3)
            # The broad opening earns no history or closure points. The expected
            # result is 50% communication × 25% = 12.5%, rounded to 13%.
            self.assertEqual([s["percentage"] for s in response.json()["grading"]["sections"]], [50, 0, 0])
            self.assertEqual(response.json()["grading"]["percentage"], 13)
            self.assertEqual(response.json()["report"]["grading"]["percentage"], 13)
            self.assertEqual(store.get_lab_run(prepared["run_id"])["report"]["grading"]["percentage"], 13)

    def test_learner_debrief_shares_the_identical_scoring_policy(self):
        snapshot, report = assessment_fixture(2, 2, 1)
        expected = result(snapshot, report)
        view = debrief(snapshot, report)
        self.assertEqual(view["grading"], expected)
        self.assertEqual(view["grading"]["percentage"], 70)
        self.assertNotIn("release", view)

    def test_legacy_report_is_preserved_and_has_no_retroactive_grade(self):
        snapshot, report = assessment_fixture()
        snapshot.pop("grading_policy")
        result(snapshot, report)
        original = dict(report)
        view = debrief(snapshot, report)
        self.assertIsNone(view["grading"]["percentage"])
        self.assertEqual(report, original)
