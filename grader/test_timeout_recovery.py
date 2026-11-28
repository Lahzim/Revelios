"""Transport recovery reuses real audit-shaped outputs; tests make no network requests."""

import copy
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from openai import APITimeoutError

from app.main import app
from db import store
from grader.test_pipeline import station


class TimeoutRecovery(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        stack.enter_context(patch.object(store, "_conn", connection))
        stack.enter_context(patch.dict("os.environ", MOCK="0"))
        stack.enter_context(patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")))
        self.client = stack.enter_context(TestClient(app))
        raw = station()
        raw.pop("release")
        self.preview = self.client.post("/assessment-lab/preview", json={"snapshot": raw, "profile": "general"}).json()
        self.integrity = {"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}
        self.grading = {"criteria": {
            key: {"status": "unable_to_assess", "score": None, "rationale": "Offline transport test",
                  "question_turn_id": None, "evidence": []}
            for key in self.preview["prepared"]["release"]["criteria"]
        }, "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
        self.review = {"verdict": "supported", "reason_codes": []}

    def post_run(self, view):
        return self.client.post(f'/assessment-lab/runs/{view["run_id"]}', json={
            "confirm": True, "runs": 1, "preview_sha256": view["preview_sha256"],
        })

    def failed(self, stage):
        count = ["integrity", "grading", "review"].index(stage)
        replies = [self.integrity, self.grading][:count] + [APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))]
        with patch("grader.assessment.llm.complete_json", side_effect=replies) as model:
            response = self.post_run(self.preview)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["report"]["reason_codes"], ["provider_timeout"])
        return response.json(), model

    def prepare_retry(self, failed):
        return self.client.post(f'/assessment-lab/runs/{failed["run_id"]}/retry-preview', json={
            "confirm": True, "runs": 1, "preview_sha256": failed["preview_sha256"],
        })

    def test_review_timeout_retries_only_review_and_preserves_the_failed_attempt(self):
        failed, calls = self.failed("review")
        self.assertEqual([call.kwargs["request_timeout"] for call in calls.call_args_list], [300, 300, 300])
        self.assertEqual(failed["report"]["provider_failure"]["timeout_seconds"], 300)
        original = copy.deepcopy(store.get_lab_run(failed["run_id"]))
        with patch("grader.assessment.llm.complete_json") as provider:
            response = self.prepare_retry(failed)
        provider.assert_not_called()
        self.assertEqual(response.status_code, 200)
        child = response.json()
        self.assertNotEqual(child["run_id"], failed["run_id"])
        self.assertEqual(child["recovery"]["reused_stages"], ["integrity", "grading"])
        self.assertEqual(child["recovery"]["model_calls_remaining"], 1)
        self.assertEqual(len(child["trace"]), 2)
        with patch("grader.assessment.llm.complete_json", return_value=self.review) as provider:
            completed = self.post_run(child)
            self.assertEqual(self.post_run(child).json(), completed.json())
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(provider.call_count, 1)
        self.assertEqual(provider.call_args.kwargs["purpose"], "checker")
        self.assertTrue(all(item["reused"] for item in completed.json()["report"]["stages"][:2]))
        self.assertNotIn("provider_failure", completed.json()["report"])
        self.assertEqual(store.get_lab_run(failed["run_id"]), original)

    def test_grading_timeout_reuses_integrity_and_makes_only_two_calls(self):
        failed, _ = self.failed("grading")
        child = self.prepare_retry(failed).json()
        self.assertEqual(child["recovery"]["model_calls_remaining"], 2)
        with patch("grader.assessment.llm.complete_json", side_effect=[self.grading, self.review]) as provider:
            completed = self.post_run(child)
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(provider.call_count, 2)
        self.assertTrue(completed.json()["report"]["stages"][0]["reused"])

    def test_changed_saved_prefix_cannot_start_a_provider_request(self):
        failed, _ = self.failed("review")
        child = self.prepare_retry(failed).json()
        store.log_assessment_stage(failed["run_id"], "review", {"error_type": "APITimeoutError"}, messages=[])
        with patch("grader.assessment.llm.complete_json") as provider:
            response = self.post_run(child)
        self.assertEqual(response.status_code, 409)
        provider.assert_not_called()

    def test_semantic_review_rejection_cannot_use_transport_recovery(self):
        rejection = {"verdict": "needs_review", "reason_codes": ["unsupported_interpretation"]}
        with patch("grader.assessment.llm.complete_json", side_effect=[self.integrity, self.grading, rejection]):
            failed = self.post_run(self.preview).json()
        self.assertIsNone(failed["recovery"])
        self.assertEqual(self.prepare_retry(failed).status_code, 409)

    def test_user_json_cannot_inject_recovery_metadata(self):
        raw = station()
        raw.pop("release")
        raw.update(resume_source_run_id="other", resume_cache_sha256="0" * 64, resume_plan={"prepared": True})
        response = self.client.post("/assessment-lab/preview", json={"snapshot": raw, "profile": "general"})
        self.assertEqual(response.status_code, 200)
        prepared = response.json()["prepared"]
        self.assertFalse(any(key.startswith("resume_") for key in prepared))
        self.assertIsNone(response.json()["recovery"])

    def test_retry_preparation_requires_matching_input_confirmation(self):
        failed, _ = self.failed("review")
        url = f'/assessment-lab/runs/{failed["run_id"]}/retry-preview'
        self.assertEqual(self.client.post(url, json={}).status_code, 422)
        self.assertEqual(self.client.post(url, json={"confirm": True, "runs": 1,
                                                   "preview_sha256": "0" * 64}).status_code, 409)
