"""Local test harness preserves exact context and prevents accidental repeated paid runs."""
import json
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from grader.test_pipeline import station


class AssessmentLab(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        self.connection = patch.object(store, "_conn", self.conn)
        self.connection.start()
        self.addCleanup(self.connection.stop)
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.client = stack.enter_context(TestClient(app))
        stack.enter_context(patch.dict("os.environ", MOCK="0"))
        stack.enter_context(patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")))

    def preview(self):
        snapshot = station()
        snapshot.pop("release")
        snapshot["transcript_complete"] = None
        response = self.client.post("/assessment-lab/preview", json={"snapshot": snapshot, "profile": "general"})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_preview_makes_no_model_calls_and_fixes_source_context(self):
        with patch("grader.assessment.llm.complete_json") as model:
            view = self.preview()
        model.assert_not_called()
        self.assertIsNone(view["report"])
        self.assertTrue(view["prepared"]["release"]["reference_context"])
        self.assertEqual(view["prepared"]["source_session_id"], "test")

    def test_run_exposes_exact_messages_and_is_idempotent(self):
        view = self.preview()
        replies = [
            {"integrity_flags": [], "available_fact_indices": []},
            {"criteria": {key: {"status": "unable_to_assess", "score": None,
                                 "rationale": "Incomplete context", "question_turn_id": None, "evidence": []}
                           for key in view["prepared"]["release"]["criteria"]},
             "integrity_flags": [], "strengths": [], "actions": []},
            {"verdict": "supported", "reason_codes": []},
        ]
        body = {"confirm": True, "runs": 1, "preview_sha256": view["preview_sha256"]}
        url = f'/assessment-lab/runs/{view["run_id"]}'
        with patch("grader.assessment.llm.complete_json", side_effect=replies) as model:
            response = self.client.post(url, json=body)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(self.client.post(url, json=body).json(), result)
        self.assertEqual(model.call_count, 3)
        self.assertEqual(len(result["trace"]), 3)
        for trace, call in zip(result["trace"], model.call_args_list):
            self.assertEqual(trace["messages"], call.args[0])
            context = json.loads(trace["messages"][1]["content"])
            self.assertEqual(context["station"]["reference_context"], view["prepared"]["release"]["reference_context"])

    def test_run_requires_confirmation_and_matching_preview(self):
        view = self.preview()
        url = f'/assessment-lab/runs/{view["run_id"]}'
        with patch("grader.assessment.llm.complete_json") as model:
            self.assertEqual(self.client.post(url, json={}).status_code, 422)
            self.assertEqual(self.client.post(url, json={"confirm": True, "runs": 1,
                                                       "preview_sha256": "0" * 64}).status_code, 409)
        model.assert_not_called()

    def test_invalid_role_is_reported_as_input_error(self):
        snapshot = station()
        snapshot["turns"][0]["role"] = ["student"]
        response = self.client.post("/assessment-lab/preview", json={"snapshot": snapshot, "profile": "general"})
        self.assertEqual(response.status_code, 422)

    def test_failed_call_remains_inspectable(self):
        view = self.preview()
        with patch("grader.assessment.llm.complete_json", side_effect=RuntimeError("test failure")):
            response = self.client.post(f'/assessment-lab/runs/{view["run_id"]}', json={
                "confirm": True, "runs": 1, "preview_sha256": view["preview_sha256"]})
        result = response.json()
        self.assertEqual(result["report"]["reason_codes"], ["provider_unavailable"])
        self.assertTrue(result["trace"][0]["messages"])
        self.assertEqual(result["trace"][0]["output"], {"error_type": "RuntimeError"})

    def test_remote_clients_cannot_inspect_inputs(self):
        with TestClient(app, client=("203.0.113.9", 5000)) as remote:
            self.assertEqual(remote.get("/assessment-lab/config").status_code, 403)
