"""Recorded conversation -> frozen context -> learner feedback. No live model calls or clinical gold scores."""

import copy
import json
import sqlite3
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from engine import core
from grader.assessment import fingerprint


class FeedbackIntegration(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        stack.enter_context(patch.object(store, "_conn", connection))
        stack.enter_context(patch.dict("os.environ", MOCK="0"))
        stack.enter_context(patch.dict("os.environ", {"MEDLEARN_STUDENT_TOKENS": ""}))
        # Local API tests use the production loopback access policy.
        stack.enter_context(patch.dict("os.environ"))
        import os
        os.environ.pop("MEDLEARN_STUDENT_TOKENS", None)
        stack.enter_context(patch.object(llm, "text_model", return_value=("openai", "test-model")))
        stack.enter_context(patch.object(llm, "_get_client", side_effect=AssertionError("Live model access forbidden")))
        self.client = stack.enter_context(TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)))
        response = self.client.post("/sessions", json={"student_id": "feedback-learner", "persona_id": "patient_02", "mode": "text"})
        self.assertEqual(response.status_code, 200)
        self.sid = response.json()["session_id"]
        self.addCleanup(core._SESSIONS.pop, self.sid, None)
        self.session = core.get_session(self.sid)
        self.case = copy.deepcopy(self.session["case"])
        self.persona = copy.deepcopy(self.session["persona"])
        self.assertEqual(self.client.get(f"/sessions/{self.sid}/debrief").status_code, 409)
        for role, text, event in (("turn", "Could you tell me why you came in?", "student-1"),
                                  ("patient_turn", self.case["facts"]["complaint"]["text"], "patient-1")):
            response = self.client.post(f"/sessions/{self.sid}/{role}", json={
                "text": text, "turn_idx": 1, "source": "typed", "delivery_status": "final",
                "association_status": "matched", "event_id": event,
            })
            self.assertEqual(response.status_code, 200)

    def provider(self, messages, **kwargs):
        self.requests.append((kwargs["purpose"], json.loads(messages[1]["content"])))
        if len(self.requests) == 1:
            return {"integrity_flags": [], "available_fact_indices": [], "unavailable_information": []}
        if len(self.requests) == 2:
            return {"criteria": {key: {"status": "unable_to_assess", "score": None,
                                      "rationale": "Offline data-flow verification", "question_turn_id": None,
                                      "evidence": []} for key in self.requests[-1][1]["station"]["criteria"]},
                    "integrity_flags": [], "strengths": [], "actions": [], "diagnosis_claims": []}
        return {"verdict": "needs_review", "reason_codes": ["offline_feedback_contract"]}

    def test_real_session_context_is_frozen_and_feedback_reads_it_without_regrading(self):
        self.requests = []
        body = {"diagnosis": "Working hypothesis supplied after the interview",
                "reflection": {"went_well": "Listened", "differently": "Explore the symptoms further"},
                "transcript_complete": True}
        with patch.object(llm, "complete_json", side_effect=self.provider) as provider:
            response = self.client.post(f"/sessions/{self.sid}/end", json=body)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(provider.call_count, 3)
        snapshot = store.get_assessment_input(self.sid)
        self.assertEqual(snapshot["assessment_profile"], "chest_discomfort")
        self.assertEqual(snapshot["case_context"], self.case)
        self.assertEqual(snapshot["case_context_sha256"], fingerprint(self.case))
        self.assertEqual(snapshot["persona_context"], self.persona)
        self.assertEqual(snapshot["persona_version"], str(self.persona["version"]))
        self.assertEqual(len(snapshot["turns"]), 2)
        for _, request in self.requests:
            self.assertEqual(request["simulation_case"], self.case)
            self.assertEqual(request["station"]["persona_context"], self.persona)
            self.assertEqual(request["post_interview_submission"], body)
            self.assertEqual(request["transcript"], snapshot["turns"])
        self.session["case"]["identity"]["name"] = "Changed after assessment"
        self.assertEqual(store.get_assessment_input(self.sid), snapshot)
        with patch.object(llm, "complete_json", side_effect=AssertionError("Reading feedback must not regrade")):
            view = self.client.get(f"/sessions/{self.sid}/debrief").json()
            self.assertEqual(self.client.post(f"/sessions/{self.sid}/end", json=body).status_code, 200)
        # The patient comes from the persona (personas/anxious.json, now Sarah Carter 40; was James Carter 61).
        identity = self.persona["identity"]
        self.assertEqual(view["patient"], {"name": identity["name"], "age": identity["age"]})
        self.assertEqual(view["transcript"], snapshot["turns"])
        self.assertEqual(view["diagnosis_given"], body["diagnosis"])
        self.assertEqual(view["reflection"], body["reflection"])
        self.assertEqual(view["assessment_context"], {"profile": "chest_discomfort", "case_context_included": True,
                                                     "persona_context_included": True})
        self.assertEqual([s["weight"] for s in view["grading"]["sections"]], [25, 15, 60])
        self.assertEqual(len(view["rubric"]), 11)
        self.assertIn("nice_chest_history", view["sources"])
        # Offline provider confirms no criterion -> provisional 70 % practice fallback (15d3a29, bc4e4fa).
        self.assertEqual((view["grading"]["percentage"], view["grading"]["status"]), (70, "provisional"))
        forbidden = {"persona_id", "persona_version", "persona_context", "persona_label", "case_context",
                     "simulation_case", "axes", "conversation_behavior", "everyday_background", "facts_and_disclosure"}

        def inspect(value):
            if isinstance(value, dict):
                self.assertTrue(forbidden.isdisjoint(value))
                for item in value.values():
                    inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)
        inspect(view)

    def test_feedback_keeps_access_checks_and_unverified_transcript_guards(self):
        self.session["mode"] = "voice"
        self.client.post(f"/sessions/{self.sid}/patient_turn", json={"text": self.case["facts"]["complaint"]["text"],
                         "turn_idx": 2, "source": "voice", "delivery_status": "generated_unverified",
                         "association_status": "matched", "event_id": "unverified-patient"})
        # Policy since 91f7d3f ("grade all saved transcript fragments as recorded"): unverified speech is
        # graded unchanged, but it keeps its delivery label so the grader and the learner can see it.
        self.requests = []
        with patch.object(llm, "complete_json", side_effect=self.provider) as provider:
            response = self.client.post(f"/sessions/{self.sid}/end", json={"transcript_complete": True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.call_count, 3)
        graded = self.requests[0][1]["transcript"]
        self.assertEqual([turn["delivery_status"] for turn in graded], ["final", "final", "generated_unverified"])
        self.assertEqual(graded[-1]["text"], self.case["facts"]["complaint"]["text"])
        view = self.client.get(f"/sessions/{self.sid}/debrief").json()
        self.assertEqual(len(view["transcript"]), 3)
        self.assertEqual(view["transcript"][-1]["delivery_status"], "generated_unverified")
        # Nothing confirmed by the offline provider: practice view shows the provisional 70 % fallback (15d3a29).
        self.assertEqual((view["grading"]["percentage"], view["grading"]["status"]), (70, "provisional"))
        self.assertEqual(self.client.get(f"/sessions/{self.sid}/debrief", headers={"Host": "untrusted.example"}).status_code, 403)
