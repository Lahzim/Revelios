"""Offline checks for shared session, transcript, and voice setup regressions."""
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MOCK", "1")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.sqlite"))
    from db import store

    monkeypatch.setattr(store, "_conn", None)
    from app.main import app
    monkeypatch.delenv("MEDLEARN_STUDENT_TOKENS", raising=False)

    with TestClient(app, base_url='http://127.0.0.1', raise_server_exceptions=False, client=('127.0.0.1', 50000)) as test_client:
        yield test_client
    if store._conn is not None:
        store._conn.close()


def test_redaction_alias_and_voice_turn_order(client, monkeypatch):
    from db import store
    from engine import core

    result = client.post("/sessions", json={"persona_id": "reserved", "mode": "voice"}).json()
    sid = result["session_id"]
    assert result["instructions"] == "" and "left arm" not in str(result)
    assert core.recall(sid, "chest pain")["fact_id"] == "complaint"
    monkeypatch.setenv("MOCK", "0")
    assert client.post(f"/sessions/{sid}/recall", json={"topic": "radiation"}).status_code == 403
    assert client.post(f"/sessions/{sid}/patient_turn", json={"text": "David.", "turn_idx": 1}).status_code == 200
    assert client.post(f"/sessions/{sid}/turn", json={"text": "Your name?", "turn_idx": 1}).status_code == 200
    assert [turn["role"] for turn in store.get_turns(sid)] == ["student", "patient"]
    report = client.post(f"/sessions/{sid}/end", json={"transcript_complete": False}).json()
    assert report["transcript_complete"] is False


def test_failed_text_turn_does_not_duplicate_and_coverage_is_unavailable(client):
    from db import store

    sid = client.post("/sessions", json={"mode": "text"}).json()["session_id"]
    message = {"text": "Do you smoke?", "event_id": "retry-question"}
    with patch("engine.core.llm.complete", side_effect=RuntimeError("simulated")):
        assert client.post(f"/sessions/{sid}/text_turn", json=message).status_code == 500
    assert [turn["text"] for turn in store.get_turns(sid)] == ["Do you smoke?"]
    with patch("engine.core.llm.complete", return_value="Yes."):
        assert client.post(f"/sessions/{sid}/text_turn", json=message).status_code == 200
    assert [turn["text"] for turn in store.get_turns(sid)] == ["Do you smoke?", "Yes."]
    assert client.post(f"/sessions/{sid}/end", json={}).json()["coverage_status"] == "unavailable"
    assert client.get("/students/demo-student/progress").json()["history"][-1]["covered"] is None


def test_cancel_pending_call_triggers_hangup(client, monkeypatch):
    monkeypatch.setenv("MOCK", "0")
    sid = client.post("/sessions", json={"persona_id": "reserved", "mode": "voice"}).json()["session_id"]
    entered, release = threading.Event(), threading.Event()

    def pending(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return "answer", "call_test"

    with patch("voice.router.llm.create_call", side_effect=pending), patch("llm.hangup_call", return_value=True) as hangup:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(client.post, "/voice/realtime", json={"session_id": sid, "sdp": "offer"})
            assert entered.wait(5)
            assert client.post(f"/sessions/{sid}/end", json={"transcript_complete": False}).status_code == 200
            release.set()
            assert future.result(timeout=5).status_code == 409
        hangup.assert_called_once_with("call_test")
