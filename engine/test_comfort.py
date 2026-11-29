import json

import pytest
from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from engine import comfort, core


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "comfort.sqlite"))
    monkeypatch.setenv("MOCK", "1")
    monkeypatch.delenv("MEDLEARN_STUDENT_TOKENS", raising=False)
    monkeypatch.setattr(store, "_conn", None)
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
        yield client
    store._conn.close()


def start(client, persona, mode):
    response = client.post("/sessions", json={"mode": mode, "persona_id": persona, "track_comfort": True})
    assert response.status_code == 200
    return "/sessions/" + response.json()["session_id"]


def test_voice_comfort_recovers_then_leaves_and_is_separate_from_grading(client, monkeypatch):
    ratings = iter(["dismissed_concern", "repaired_exchange", "pressured_patient", "hostile_language"])
    observed = []

    def classify(messages, **kwargs):
        assert kwargs["purpose"] == "rater"
        observed.append(json.loads(messages[-1]["content"]))
        return {"reaction": next(ratings)}

    monkeypatch.setattr(llm, "complete_json", classify)
    path = start(client, "patient_02", "voice")

    def turn(idx, text, status="final"):
        result = client.post(path + "/turn", json={"text": text, "turn_idx": idx, "event_id": f"speech-{idx}",
                                                 "source": "voice", "delivery_status": status})
        assert result.status_code == 200
        return result.json()

    first = turn(1, "You're overreacting.")
    assert "tearful" in first["delivery_direction"] and not first["patient_left"]
    assert turn(1, "You're overreacting.") == first
    assert "tearful" in turn(2, "I am", "unverified")["delivery_direction"]
    recovered = turn(2, "I am sorry. I can see why this worries you.")["delivery_direction"]
    assert "tearful" not in recovered and "tension ease" in recovered
    assert "tearful" in turn(3, "Just answer or you can go.")["delivery_direction"]
    assert turn(4, "You're wasting my time.")["patient_left"]
    assert [sample["current_comfort"] for sample in observed] == [3, 2, 3, 2]

    report = client.post(path + "/end", json={"transcript_complete": False}).json()
    view = client.get(path + "/debrief").json()
    history = view["comfort"]
    assert history == report["comfort"]
    assert (history["start"], history["end"], history["patient_left"]) == (3, 1, True)
    assert [(c["before"], c["after"]) for c in history["changes"]] == [(3, 2), (2, 3), (3, 2), (2, 1)]
    assert [c["turn_id"] for c in history["changes"]] == [turn["id"] for turn in view["transcript"]]
    frozen = store.get_assessment_input(view["session_id"])
    assert frozen["assessment_evidence"] == "transcript"
    assert "comfort" not in frozen and "comfort" not in frozen["persona_context"]


def test_text_departure_is_terminal_and_idempotent(client, monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *args, **kwargs: {"reaction": "hostile_language"})
    path = start(client, "patient_02", "text")
    first = client.post(path + "/text_turn", json={"text": "Question one", "event_id": "first"})
    assert not first.json()["patient_left"] and "tearful" in first.json()["delivery_direction"]
    departure = {"text": "Question two", "event_id": "second"}
    result = client.post(path + "/text_turn", json=departure).json()
    assert result["patient_left"] and result["patient_text"] == comfort.FAREWELL
    assert client.post(path + "/text_turn", json=departure).json() == result
    assert client.post(path + "/text_turn", json={"text": "More?", "event_id": "third"}).status_code == 409
    tail = client.get(path + "/conversation").json()["messages"]
    assert len(tail) == 4 and tail[-1]["text"] == comfort.FAREWELL


def test_persona_defaults_and_unavailable_rating(client, monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *args, **kwargs: {"reaction": ["unrecognized"]})
    for persona, baseline, style in [("patient_01", 5, "angry"), ("patient_02", 3, "tearful"),
                                     ("patient_03", 7, "angry"), ("patient_04", 5, "tearful")]:
        path = start(client, persona, "voice")
        session_id = path.rsplit("/", 1)[-1]
        session = core.get_session(session_id)
        assert session["comfort"] == baseline and session["distress_style"] == style
        assert style in comfort.direction(2, style)
        response = client.post(path + "/turn", json={"text": "Where does it hurt?", "delivery_status": "final"})
        assert response.status_code == 200 and not response.json()["patient_left"]
        history = store.get_comfort_history(session_id, baseline)
        assert history == {"start": baseline, "end": baseline, "patient_left": False, "changes": [], "unrated_turns": 1}


def test_tracked_voice_call_waits_for_comfort_before_generating(client, monkeypatch):
    monkeypatch.setenv("MOCK", "0")
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test-key")
    requests = []

    class SDPResponse:
        headers = {"Location": "/calls/test-comfort"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return b"test-answer"

    def exchange(request, **kwargs):
        session_part = request.data.decode().split('name="session"\r\n\r\n', 1)[1].split("\r\n", 1)[0]
        requests.append(json.loads(session_part))
        return SDPResponse()

    monkeypatch.setattr(llm.urllib.request, "urlopen", exchange)
    path = start(client, "patient_02", "voice")
    session_id = path.rsplit("/", 1)[-1]
    result = client.post("/voice/realtime", json={"session_id": session_id, "sdp": "test-offer"})
    assert result.status_code == 200 and result.json()["manual_response"]
    vad = requests[0]["audio"]["input"]["turn_detection"]
    assert vad["create_response"] is False and vad["interrupt_response"] is True
    assert "slightly tense" in requests[0]["instructions"]
