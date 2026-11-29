import json
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.main import app
from db import store
from grader.assessment import fingerprint
from grader.test_scoring import assessment_fixture


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("MEDLEARN_STUDENT_TOKENS", raising=False)
    with closing(sqlite3.connect(":memory:", check_same_thread=False)) as connection:
        connection.row_factory = sqlite3.Row
        monkeypatch.setattr(store, "_conn", connection)
        with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as api:
            yield api


def test_progress_matches_saved_feedback_and_omits_other_learners(client, monkeypatch):
    learner_token = "alice-test-token-1"
    alice = {"X-Medlearn-Token": learner_token}
    monkeypatch.setenv("MEDLEARN_STUDENT_TOKENS", json.dumps({"alice": learner_token, "bob": "bob-test-token-1234"}))
    store.start_session("attempt", "alice", "chest", "reserved", "voice", "David Miller", comfort_start=5)
    store.start_session("in-progress", "alice", "chest", "reserved", "voice", "David Miller")
    store.start_session("other-student", "bob", "chest", "reserved", "voice", "Private patient")
    store.freeze_assessment("other-student", {})

    context, report = assessment_fixture(2, 2, 1)
    turn_id = store.log_turn("attempt", 1, "student", "Where shall we start?", source="typed",
                             delivery_status="final", association_status="matched")
    store.log_comfort("attempt", turn_id, 5, 6, "acknowledged_concern")
    snapshot = store.freeze_assessment("attempt", context)
    for criterion in report["criteria"].values():
        criterion["question_turn_id"] = turn_id
        criterion["evidence"][0]["turn_id"] = turn_id
    report.update(session_id="attempt", input_sha256=fingerprint(snapshot))
    store.publish_assessment("attempt", report)

    response = client.get("/students/alice/practice-progress", headers=alice)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    attempt, = response.json()["attempts"]
    feedback = client.get("/sessions/attempt/debrief", headers=alice).json()
    assert attempt["session_id"] == "attempt" and attempt["has_feedback"]
    assert attempt["percentage"] == feedback["grading"]["percentage"] == 70
    assert [section["percentage"] for section in attempt["sections"]] == [100, 100, 50]
    assert attempt["comfort"] == {"start": 5, "end": 6, "patient_left": False}
    assert "transcript" not in attempt and "snapshot" not in attempt
    assert client.get("/students/bob/practice-progress", headers=alice).status_code == 403


def test_progress_distinguishes_processing_interrupted_and_demo_attempts(client):
    path = "/students/alice/practice-progress"
    assert client.get(path).json()["attempts"] == []
    for sid in ("interrupted", "demo", "analysis-only"):
        store.start_session(sid, "alice", "chest", "reserved", "eval" if sid == "analysis-only" else "text")
        # Each attempt had a real question: the 70 % default never applies to an empty interview.
        store.log_turn(sid, 1, "student", "Where does it hurt?", source="typed", delivery_status="final",
                       association_status="matched", event_id=f"{sid}-q1")
        store.freeze_assessment(sid, {"mock": sid == "demo"})
    lease = store.claim_assessment("interrupted")
    by_id = {entry["session_id"]: entry for entry in client.get(path).json()["attempts"]}
    assert set(by_id) == {"interrupted", "demo"}
    assert by_id["interrupted"]["status"] == "processing"
    assert by_id["demo"]["status"] == "demo" and by_id["demo"]["percentage"] is None
    store.release_assessment("interrupted", lease)
    by_id = {entry["session_id"]: entry for entry in client.get(path).json()["attempts"]}
    assert by_id["interrupted"]["status"] == "provisional" and by_id["interrupted"]["percentage"] == 70
