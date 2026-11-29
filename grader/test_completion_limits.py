"""Offline output-limit regressions. Test doubles are protocol checks, never grading results."""

import copy
import sqlite3
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from grader.assessment import assess
from grader.test_pipeline import outputs, station


class CompletionGateway(unittest.TestCase):
    def test_incomplete_text_is_never_parsed_and_only_safe_diagnostics_are_retained(self):
        for finish in ("length", "content_filter", "tool_calls", "unexpected provider text"):
            with self.subTest(finish=finish):
                client = MagicMock()
                client.with_options.return_value = client
                client.chat.completions.create.return_value = SimpleNamespace(
                    choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content='{"ok":true}'))],
                    usage=SimpleNamespace(prompt_tokens=100, completion_tokens=4000), model="gpt-4o-mini",
                )
                with patch.dict("os.environ", MOCK="0"), patch.object(llm, "_get_client", return_value=(client, "openai")), \
                     patch.object(store, "log_llm_call") as log, \
                     self.assertRaises(llm.IncompleteResponseError) as caught:
                    llm.complete_json([], purpose="grader", session_id="test", max_tokens=4000)
                self.assertEqual(caught.exception.diagnostics(), {
                    "finish_reason": finish if finish != "unexpected provider text" else "other",
                    "max_tokens": 4000, "output_tokens": 4000,
                })
                log.assert_called_once()
                self.assertEqual(log.call_args.args[5], 4000)
                client.chat.completions.create.assert_called_once()
                client.with_options.assert_called_once_with(timeout=60.0, max_retries=0)

    def test_supported_models_have_room_for_evidence_without_changing_other_callers(self):
        for model in ("gpt-4o-mini", "gpt-4o-mini-2024-07-18", "gpt-4o-2024-08-06", "test-model"):
            with self.subTest(model=model):
                snapshot = station()
                snapshot["model"] = model
                with patch.object(llm, "text_model", return_value=("openai", model)), \
                     patch.object(llm, "complete_json", side_effect=outputs()) as provider, \
                     patch.object(store, "log_assessment_stage"):
                    report = assess(snapshot)
                self.assertEqual(report["status"], "assessed")
                self.assertEqual([c.kwargs["max_tokens"] for c in provider.call_args_list],
                                 [4000, 4000, 4000])
                self.assertEqual([c.kwargs["request_timeout"] for c in provider.call_args_list], [300, 300, 300])


class CompletionRecovery(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        stack.enter_context(patch.object(store, "_conn", connection))
        stack.enter_context(patch.dict("os.environ", MOCK="0"))
        stack.enter_context(patch.object(llm, "text_model", return_value=("openai", "gpt-4o-mini")))
        self.client = stack.enter_context(TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)))
        raw = station()
        raw.pop("release")
        self.preview = self.client.post("/assessment-lab/preview", json={"snapshot": raw, "profile": "general"}).json()
        self.integrity = {"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}
        self.grading = {"criteria": {
            key: {"status": "unable_to_assess", "score": None, "rationale": "Offline output-limit test",
                  "question_turn_id": None, "evidence": []}
            for key in self.preview["prepared"]["release"]["criteria"]
        }, "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
        self.review = {"verdict": "supported", "reason_codes": []}

    def post(self, view, suffix=""):
        return self.client.post(f'/assessment-lab/runs/{view["run_id"]}{suffix}', json={
            "confirm": True, "runs": 1, "preview_sha256": view["preview_sha256"],
        })

    def fail(self, error, stage="grading"):
        results = [self.integrity] + ([self.grading] if stage == "review" else []) + [error]
        with patch.object(llm, "complete_json", side_effect=results) as provider:
            failed = self.post(self.preview).json()
        self.assertEqual(provider.call_count, len(results))
        return failed

    def test_output_limit_preserves_parent_and_reuses_only_completed_stages(self):
        for stage in ("grading", "review"):
            with self.subTest(stage=stage):
                # Each subcase has an independent preview, with no inherited results.
                if stage == "review":
                    raw = station()
                    raw.pop("release")
                    self.preview = self.client.post("/assessment-lab/preview", json={"snapshot": raw, "profile": "general"}).json()
                failed = self.fail(llm.IncompleteResponseError("length", 12000, 12000), stage)
                self.assertEqual(failed["report"]["reason_codes"], ["provider_output_limit"])
                self.assertNotIn("validation_failure", failed["report"])
                self.assertTrue(all(r["score"] is None for r in failed["report"]["criteria"].values()))
                self.assertEqual(failed["trace"][-1]["output"], {
                    "error_type": "IncompleteResponseError", "finish_reason": "length",
                    "max_tokens": 12000, "output_tokens": 12000,
                })
                original = copy.deepcopy(store.get_lab_run(failed["run_id"]))
                with patch.object(llm, "complete_json") as provider:
                    child = self.post(failed, "/retry-preview").json()
                provider.assert_not_called()
                remaining = 2 if stage == "grading" else 1
                self.assertEqual(child["recovery"]["model_calls_remaining"], remaining)
                with patch.object(llm, "complete_json", side_effect=[self.grading, self.review][-remaining:]) as provider:
                    response = self.post(child)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(provider.call_count, remaining)
                self.assertTrue(response.json()["report"]["stages"][0]["reused"])
                self.assertEqual(store.get_lab_run(failed["run_id"]), original)

    def test_content_filter_is_distinct_and_cannot_resume_as_an_output_limit(self):
        failed = self.fail(llm.IncompleteResponseError("content_filter", 12000, 32))
        self.assertEqual(failed["report"]["reason_codes"], ["provider_incomplete_response"])
        self.assertIsNone(failed["recovery"])
        with patch.object(llm, "complete_json") as provider:
            self.assertEqual(self.post(failed, "/retry-preview").status_code, 409)
        provider.assert_not_called()

    def test_legacy_error_requires_recorded_usage_and_never_changes_the_old_report(self):
        failed = self.fail(ValueError("Incomplete model response"))
        self.assertIsNone(failed["recovery"])
        original = copy.deepcopy(store.get_lab_run(failed["run_id"]))
        store.log_llm_call(failed["run_id"], "checker", "openai", "gpt-4o-mini", 500, 120, 1000)
        store.log_llm_call(failed["run_id"], "grader", "openai", "gpt-4o-mini", 900, 4000, 52000)
        diagnosed = self.client.get(f'/assessment-lab/runs/{failed["run_id"]}').json()
        self.assertTrue(diagnosed["failure_diagnostics"]["inferred_from_recorded_usage"])
        self.assertEqual(diagnosed["recovery"]["model_calls_remaining"], 2)
        with patch.object(llm, "complete_json") as provider:
            child = self.post(diagnosed, "/retry-preview").json()
        provider.assert_not_called()
        self.assertEqual(child["recovery"]["reused_stages"], ["integrity"])
        self.assertEqual(store.get_lab_run(failed["run_id"]), original)
        usage = store.assessment_call_usage(failed["run_id"])
        usage[-1]["output_tokens"] = 3999
        with patch.object(store, "assessment_call_usage", return_value=usage):
            rejected = self.client.get(f'/assessment-lab/runs/{failed["run_id"]}').json()
        self.assertIsNone(rejected["failure_diagnostics"])
        self.assertIsNone(rejected["recovery"])

    def test_session_output_limit_does_not_publish_a_permanent_learner_report(self):
        with patch.dict("os.environ", MOCK="1"):
            session_id = self.client.post("/sessions", json={"mode": "text"}).json()["session_id"]
        failed = {"status": "unable_to_assess", "mock": False, "reason_codes": ["provider_output_limit"],
                  "criteria": {}, "strengths": [], "actions": []}
        with patch("grader.router.assess", return_value=failed):
            response = self.client.post(f"/sessions/{session_id}/end", json={})
        self.assertEqual(response.status_code, 503)
        self.assertIsNone(store.get_report(session_id))
