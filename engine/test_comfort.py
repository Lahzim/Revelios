import json

import pytest
from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from engine import DEPARTURE_FAREWELL, core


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


def test_voice_comfort_reaches_one_and_recovers_without_ending_the_interview(client, monkeypatch):
    ratings = iter(["dismissed_concern", "repaired_exchange", "pressured_patient", "hostile_language",
                    "routine_exchange", "repaired_exchange"])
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
    assert first == {"ok": True, "comfort": 2}
    assert turn(1, "You're overreacting.") == first
    assert turn(2, "I am", "unverified") == {"ok": True}
    assert turn(2, "I am sorry. I can see why this worries you.")["comfort"] == 3
    assert turn(3, "Just answer or you can go.")["comfort"] == 2
    assert turn(4, "You're wasting my time.") == {"ok": True, "comfort": 1}
    assert turn(5, "When did it start?")["comfort"] == 1
    assert turn(6, "I'm sorry for being abrupt.")["comfort"] == 2
    assert [sample["current_comfort"] for sample in observed] == [3, 2, 3, 2, 1, 1]

    report = client.post(path + "/end", json={"transcript_complete": False}).json()
    view = client.get(path + "/debrief").json()
    history = view["comfort"]
    assert history == report["comfort"]
    assert (history["start"], history["end"], history["patient_left"]) == (3, 2, False)
    assert [(c["before"], c["after"]) for c in history["changes"]] == [(3, 2), (2, 3), (3, 2), (2, 1), (1, 2)]
    assert [c["turn_id"] for c in history["changes"]] == [
        turn["id"] for turn in view["transcript"] if turn["text"] != "When did it start?"
    ]
    frozen = store.get_assessment_input(view["session_id"])
    assert frozen["assessment_evidence"] == "transcript"
    assert "comfort" not in frozen and "comfort" not in frozen["persona_context"]


def test_text_departure_is_terminal_and_idempotent(client, monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *args, **kwargs: {"reaction": "hostile_language"})
    answers = iter(["It started on Tuesday.", DEPARTURE_FAREWELL])
    monkeypatch.setattr(llm, "complete", lambda *args, **kwargs: next(answers))
    path = start(client, "patient_02", "text")
    first_question = {"text": "When did it start?", "event_id": "first"}
    first = client.post(path + "/text_turn", json=first_question).json()
    assert not first["patient_left"] and first["comfort"] == 2
    departure = {"text": "You're a complete idiot.", "event_id": "second"}
    result = client.post(path + "/text_turn", json=departure).json()
    assert result["patient_left"] and result["patient_text"] == DEPARTURE_FAREWELL
    assert client.post(path + "/text_turn", json=departure).json() == result
    assert client.post(path + "/text_turn", json=first_question).json() == first
    assert client.post(path + "/text_turn", json={"text": "More?", "event_id": "third"}).status_code == 409
    tail = client.get(path + "/conversation").json()["messages"]
    assert len(tail) == 4 and tail[-1]["text"] == DEPARTURE_FAREWELL


def test_persona_defaults_and_unavailable_rating(client, monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *args, **kwargs: {"reaction": ["unrecognized"]})
    for persona, baseline in [("patient_01", 5), ("patient_02", 3), ("patient_03", 7), ("patient_04", 5)]:
        path = start(client, persona, "voice")
        session_id = path.rsplit("/", 1)[-1]
        session = core.get_session(session_id)
        assert session["comfort"] == baseline
        response = client.post(path + "/turn", json={"text": "Where does it hurt?", "delivery_status": "final"})
        assert response.status_code == 200 and response.json() == {"ok": True, "comfort": baseline}
        history = store.get_comfort_history(session_id, baseline)
        assert history == {"start": baseline, "end": baseline, "patient_left": False, "changes": [], "unrated_turns": 1}


def test_tracked_voice_call_generates_without_waiting_for_comfort(client, monkeypatch):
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
    assert result.status_code == 200 and result.json()["comfort_tracking"]
    vad = requests[0]["audio"]["input"]["turn_detection"]
    assert vad["create_response"] is True and vad["interrupt_response"] is True
    instructions = requests[0]["instructions"]
    assert DEPARTURE_FAREWELL in instructions and "comfort" not in instructions.lower()


def test_voice_departure_uses_the_saved_patient_reply_at_any_score(client, monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *args, **kwargs: {"reaction": "routine_exchange"})
    path = start(client, "patient_03", "voice")
    sid = path.rsplit("/", 1)[-1]
    question = {"text": "You're a complete idiot.", "turn_idx": 1, "delivery_status": "final"}
    assert client.post(path + "/turn", json=question).json()["comfort"] == 7
    reply = {"text": DEPARTURE_FAREWELL, "turn_idx": 1, "source": "voice"}
    assert not client.post(path + "/patient_turn", json={**reply, "delivery_status": "interrupted"}).json()["patient_left"]
    assert not client.post(path + "/patient_turn", json={**reply, "association_status": "unmatched",
                                                       "delivery_status": "generated_unverified"}).json()["patient_left"]
    assert not store.get_comfort_history(sid, 7)["patient_left"]
    assert client.post(path + "/patient_turn", json={**reply, "delivery_status": "generated_unverified"}).json()["patient_left"]
    history = store.get_comfort_history(sid, 7)
    assert history["end"] == 7 and history["patient_left"]
