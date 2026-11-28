"""STUB patient engine, created by the integrator so everyone can start. Owner from now on: P2.

P2 replaces everything here with the real case files, personas, gate and trust logic.
The two public functions below are part of the shared interface; keep their names and signatures:
    get_session(session_id) -> dict
    text_turn(session_id, student_text) -> dict
"""
import asyncio
import uuid
from typing import Any

from db import store

# In-memory live state. P2 owns this; others read it through get_session().
_SESSIONS: dict[str, dict[str, Any]] = {}
_QUEUES: dict[str, list[asyncio.Queue]] = {}

# Canned answers so the flow works before the real engine exists.
_STUB_FACTS = {
    "smok": ("f_smoking", "vague", "Now and then."),
    "chest": ("f_chest_pain", "partial", "A tightness in my chest. Mostly on the stairs."),
    "medic": ("f_meds", "vague", "Nothing special."),
    "pill": ("f_meds", "vague", "Nothing special."),
}


def create_session(student_id: str, case_id: str, persona_id: str, mode: str) -> dict:
    sid = uuid.uuid4().hex[:12]
    _SESSIONS[sid] = {"id": sid, "student_id": student_id, "case_id": case_id, "persona_id": persona_id,
                      "mode": mode, "turn_idx": 0, "trust": 50.0, "unlocked": []}
    store.start_session(sid, student_id, case_id, persona_id, mode)
    return _SESSIONS[sid]


def get_session(session_id: str) -> dict:
    return _SESSIONS[session_id]


def patient_instructions(session_id: str) -> str:
    """System prompt for the patient (voice + text). P2 writes the real one in engine/prompts/."""
    return ("[STUB] You are Klaus, 58, a truck driver. You speak plain English, downplay everything, "
            "and never mention medical facts unless asked. Use the recall tool to look up facts.")


def recall(session_id: str, topic: str) -> dict:
    """Gate. Returns the text the patient may say about `topic`, logs request + result."""
    s = _SESSIONS[session_id]
    key = next((k for k in _STUB_FACTS if k in topic.lower()), None)
    if key:
        fact_id, stage, text = _STUB_FACTS[key]
        if fact_id not in s["unlocked"]:
            s["unlocked"].append(fact_id)
        store.log_unlock(session_id, s["turn_idx"], topic, fact_id, stage)
        emit(session_id, {"type": "unlock", "fact_id": fact_id, "stage": stage})
        return {"fact_id": fact_id, "stage": stage, "text": text}
    store.log_unlock(session_id, s["turn_idx"], topic, None, "none")
    return {"fact_id": None, "stage": "none", "text": "I don't really know what to tell you about that."}


def record_student(session_id: str, text: str) -> None:
    s = _SESSIONS[session_id]
    s["turn_idx"] += 1
    store.log_turn(session_id, s["turn_idx"], "student", text)
    emit(session_id, {"type": "transcript", "role": "student", "text": text})


def record_patient(session_id: str, text: str) -> None:
    s = _SESSIONS[session_id]
    store.log_turn(session_id, s["turn_idx"], "patient", text)
    emit(session_id, {"type": "transcript", "role": "patient", "text": text})
    emit(session_id, {"type": "mood", "tag": "neutral"})


def text_turn(session_id: str, student_text: str) -> dict:
    """THE ONLY text-mode patient (used by P1's text fallback and by P3's eval). STUB: keyword lookup."""
    record_student(session_id, student_text)
    result = recall(session_id, student_text)
    record_patient(session_id, result["text"])
    return {"patient_text": result["text"], "unlocked": result["fact_id"], "stage": result["stage"],
            "trust": _SESSIONS[session_id]["trust"]}


# --- SSE fan-out ---------------------------------------------------------------
def subscribe(session_id: str) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue()
    _QUEUES.setdefault(session_id, []).append(q)
    return q


def emit(session_id: str, event: dict) -> None:
    for q in _QUEUES.get(session_id, []):
        q.put_nowait(event)
