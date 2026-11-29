"""A finished interview has a practice grade without fabricating rubric evidence."""

import os
import sqlite3
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from grader.assessment import fingerprint
from grader.scoring import CURRENT_VERSION, grading_policy, summarize
from grader.test_scoring import assessment_fixture


def test_provisional_grade_keeps_confirmed_credit_and_does_not_create_ratings():
    snapshot, report = assessment_fixture(communication=2, history=0, closure=0)
    cards = snapshot["release"]["criteria"]
    cards["clarification"]["allow_na"] = True
    snapshot["grading_policy"] = grading_policy(cards, version=CURRENT_VERSION)
    report.update(status="needs_review", reason_codes=["insufficient_or_compromised_evidence"],
                  input_sha256=fingerprint(snapshot))
    for key in ("opening", "patient_perspective", "clarification"):
        report["criteria"][key].update(
            status="not_applicable" if key == "clarification" else "unable_to_assess",
            score=None, question_turn_id=None, evidence=[],
        )

    assert summarize(snapshot, report)["percentage"] is None
    grade = summarize(snapshot, report, practice_grade=True)
    assert grade["status"] == "provisional"
    assert grade["percentage"] == 15
    assert [section["percentage"] for section in grade["sections"]] == [60, 0, 0]
    assert [section["status"] for section in grade["sections"]] == ["provisional", "available", "available"]
    assert grade["criterion_percentages"]["opening"] is None
    assert grade["criterion_percentages"]["clarification"] == 0
    assert grade["criterion_percentages"]["clear_language"] == 100
    assert grade["criterion_defaults"] == {"opening": 70, "patient_perspective": 70}


def test_provider_interruption_has_retryable_grade_through_the_feedback_api():
    with sqlite3.connect(":memory:", check_same_thread=False) as conn:
        conn.row_factory = sqlite3.Row
        with patch.object(store, "_conn", conn), patch.dict(os.environ, MOCK="0"), \
             patch("llm._get_client", side_effect=AssertionError("No provider calls during this test")):
            os.environ.pop("MEDLEARN_STUDENT_TOKENS", None)
            with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
                sid = client.post("/sessions", json={"mode": "text"}).json()["session_id"]
                endpoint = f"/sessions/{sid}"
                # One real student question, so the interrupted attempt gets the provisional default.
                store.log_turn(sid, 1, "student", "Where does it hurt?", source="typed", delivery_status="final",
                               association_status="matched", event_id="q1")
                assert client.get(f"{endpoint}/debrief").status_code == 409
                timeout = {"status": "unable_to_assess", "mock": False, "reason_codes": ["provider_timeout"]}
                with patch("grader.router.assess", return_value=timeout):
                    assert client.post(f"{endpoint}/end", json={"diagnosis": "Working hypothesis"}).status_code == 503

                lease = store.claim_assessment(sid)
                assert client.get(f"{endpoint}/debrief").status_code == 409
                assert client.get(f"{endpoint}/assessment-status").json()["state"] == "running"
                store.release_assessment(sid, lease)

                response = client.get(f"{endpoint}/debrief")
                assert response.status_code == 200
                feedback = response.json()
                assert feedback["grading"]["percentage"] == 70
                assert feedback["grading"]["status"] == "provisional"
                assert [section["percentage"] for section in feedback["grading"]["sections"]] == [70, 70, 70]
                assert feedback["grading"]["criterion_percentages"] == {}
                assert feedback["diagnosis_given"] == "Working hypothesis"
                assert feedback["reason_codes"] == ["assessment_interrupted"]
                assert client.get(f"{endpoint}/assessment-status").json() == feedback["processing"]
                assert store.get_report(sid) is None


def test_rate_limit_and_bad_key_are_retryable_not_saved():
    """A 429 or auth error during grading must not lock the session at the default grade."""
    for code in ("provider_rate_limited", "provider_authentication_failed"):
        with sqlite3.connect(":memory:", check_same_thread=False) as conn:
            conn.row_factory = sqlite3.Row
            with patch.object(store, "_conn", conn), patch.dict(os.environ, MOCK="0"), \
                 patch("llm._get_client", side_effect=AssertionError("No provider calls during this test")):
                os.environ.pop("MEDLEARN_STUDENT_TOKENS", None)
                with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
                    sid = client.post("/sessions", json={"mode": "text"}).json()["session_id"]
                    failed = {"status": "unable_to_assess", "mock": False, "reason_codes": [code]}
                    with patch("grader.router.assess", return_value=failed):
                        assert client.post(f"/sessions/{sid}/end", json={}).status_code == 503, code
                    assert store.get_report(sid) is None, code
