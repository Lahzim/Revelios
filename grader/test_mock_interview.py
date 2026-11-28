"""Replay an invented Avelios-style opening offline, without measuring learner performance."""
import os
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from grader.assessment import Findings, validate


class MockInterview(unittest.TestCase):
    def test_reserved_patient_opening(self):
        conversation = [
            ("student", "What would you like to talk about today?"),
            ("patient", "I'm not sure where to start."),
            ("student", "Take your time. What's on your mind?"),
            ("patient", "[inaudible]"),
        ]
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(conn.close)
        conn.row_factory = sqlite3.Row
        tokens = '{"demo-student":"test-access-token-12345"}'
        with patch.object(store, "_conn", conn), patch.dict(os.environ, MOCK="1", MEDLEARN_STUDENT_TOKENS=tokens), TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
            headers={"X-Medlearn-Token": "test-access-token-12345"},
        ) as client:
            session = client.post("/sessions", json={"mode": "text"})
            session.raise_for_status()
            sid = session.json()["session_id"]
            for speaker, text in conversation:
                path = "turn" if speaker == "student" else "patient_turn"
                client.post(f"/sessions/{sid}/{path}", json={"text": text}).raise_for_status()
            url = f"/sessions/{sid}/end"
            response = client.post(url, json={})
            response.raise_for_status()
            report = response.json()
            self.assertTrue(report["mock"])
            self.assertEqual(report["status"], "unable_to_assess")
            self.assertIn("mock_session", report["reason_codes"])
            self.assertFalse(report["criteria"])
            self.assertEqual(client.post(url, json={}).json(), report)
            turns = store.get_turns(sid)
            self.assertEqual([(t["role"], t["text"]) for t in turns], conversation)

        # Hand-authored candidates test evidence validation only.
        opening = {"turn_id": turns[0]["id"], "quote": conversation[0][1]}
        card = SimpleNamespace(allow_na=False)
        station = SimpleNamespace(criteria={"opening": card, "response_to_cue": card})
        candidate = Findings.model_validate({
            "criteria": {
                "opening": {"status": "rated", "score": 2, "rationale": "Invites the patient's agenda.",
                            "question_turn_id": turns[0]["id"], "evidence": [opening]},
                "response_to_cue": {"status": "unable_to_assess", "score": None,
                                    "rationale": "The closing patient cue is inaudible.",
                                    "question_turn_id": None, "evidence": []}},
            "integrity_flags": [{"reason": "unreliable_transcription", "affected": ["response_to_cue"],
                                 "evidence": [{"turn_id": turns[-1]["id"], "quote": "[inaudible]"}]}],
            "strengths": [{"criterion": "opening", "text": "You invited the patient's agenda.", "evidence": [opening]}],
            "actions": []})
        validate(candidate, station, turns)
        compromised = candidate.criteria["response_to_cue"]
        compromised.status = "rated"
        compromised.score = 0
        compromised.evidence = candidate.criteria["opening"].evidence
        with self.assertRaisesRegex(ValueError, "compromised rating"):
            validate(candidate, station, turns)
