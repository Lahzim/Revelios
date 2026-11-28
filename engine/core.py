"""Shared patient session adapter using the existing case and persona profiles."""
import asyncio
import json
import threading
import uuid
from pathlib import Path
from typing import Any

import engine
import llm
from db import store

ROOT = Path(__file__).resolve().parent.parent
_SESSIONS: dict[str, dict[str, Any]] = {}
_QUEUES: dict[str, list[tuple[asyncio.Queue, asyncio.AbstractEventLoop]]] = {}
PERSONAS = {
    "reserved": ("reserved.json", "cedar"),
    "anxious": ("anxious.json", "marin"),
    # The scaffold used this provisional ID before the actual profiles existed.
    "klaus_downplayer": ("reserved.json", "cedar"),
    "reserved_downplayer": ("reserved.json", "cedar"),
    "anxious_talker": ("anxious.json", "marin"),
}
CASE_IDS = {"chest_pain_01", "chest_tightness_draft"}
TOPIC_ALIASES = {"chest pain": "complaint", "chest tightness": "complaint", "chest": "complaint",
                 "smoke": "smoking", "smoker": "smoking", "smoking history": "smoking"}


def create_session(student_id: str, case_id: str, persona_id: str, mode: str) -> dict:
    if case_id not in CASE_IDS or persona_id not in PERSONAS or mode not in {"voice", "text", "eval"}:
        raise ValueError("Unknown case, persona, or session mode")
    filename, voice = PERSONAS[persona_id]
    case = engine.load_case()
    persona = json.loads((ROOT / "personas" / filename).read_text(encoding="utf-8"))
    sid = uuid.uuid4().hex
    session = {"id": sid, "student_id": student_id, "case_id": case_id, "persona_id": persona_id,
               "mode": mode, "turn_idx": 0, "trust": 50.0, "unlocked": [],
               "case": case, "persona": persona, "voice": voice,
               "lock": threading.RLock(), "closed": False, "call_id": None}
    store.start_session(sid, student_id, case_id, persona_id, mode)
    _SESSIONS[sid] = session
    return session


def get_session(session_id: str) -> dict:
    return _SESSIONS[session_id]


def patient_instructions(session_id: str) -> str:
    session = get_session(session_id)
    return engine.instructions(session["persona"], session["case"])


def recall(session_id: str, topic: str) -> dict:
    """Return an exact case topic; a retrieval is not proof that a fact was spoken."""
    session = get_session(session_id)
    key = topic.strip().lower()
    key = TOPIC_ALIASES.get(key, key)
    result = engine.recall(session["case"], key)
    fact_id = result.get("fact_id")
    stage = session["case"]["facts"][key]["stage"] if fact_id else "none"
    if fact_id and fact_id not in session["unlocked"]:
        session["unlocked"].append(fact_id)
    store.log_unlock(session_id, session["turn_idx"], topic, fact_id, stage)
    if fact_id:
        emit(session_id, {"type": "unlock", "fact_id": fact_id, "stage": stage})
    return {"fact_id": fact_id, "stage": stage, "text": result.get("fact", "I don't know.")}


def record_student(session_id: str, text: str, turn_idx: int | None = None) -> None:
    session = get_session(session_id)
    with session["lock"]:
        idx = turn_idx if turn_idx is not None else session["turn_idx"] + 1
        session["turn_idx"] = max(session["turn_idx"], idx)
        store.log_turn(session_id, idx, "student", text)
    emit(session_id, {"type": "transcript", "role": "student", "text": text})


def record_patient(session_id: str, text: str, turn_idx: int | None = None) -> None:
    session = get_session(session_id)
    with session["lock"]:
        idx = turn_idx if turn_idx is not None else session["turn_idx"]
        store.log_turn(session_id, idx, "patient", text)
    emit(session_id, {"type": "transcript", "role": "patient", "text": text})


def text_turn(session_id: str, student_text: str) -> dict:
    """Use the same patient prompt and saved conversation for the one text path."""
    session = get_session(session_id)
    with session["lock"]:
        messages = [{"role": "system", "content": patient_instructions(session_id)}]
        messages.extend({"role": "user" if turn["role"] == "student" else "assistant", "content": turn["text"]}
                        for turn in store.get_turns(session_id))
        messages.append({"role": "user", "content": student_text})
        answer = llm.complete(messages, purpose="patient", session_id=session_id)
        record_student(session_id, student_text)
        record_patient(session_id, answer)
        return {"patient_text": answer, "unlocked": None, "stage": "none", "trust": session["trust"]}


def subscribe(session_id: str) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue()
    _QUEUES.setdefault(session_id, []).append((queue, asyncio.get_running_loop()))
    return queue


def unsubscribe(session_id: str, queue: asyncio.Queue) -> None:
    _QUEUES[session_id] = [(q, loop) for q, loop in _QUEUES.get(session_id, []) if q is not queue]


def emit(session_id: str, event: dict) -> None:
    for queue, loop in list(_QUEUES.get(session_id, [])):
        if not loop.is_closed():
            loop.call_soon_threadsafe(queue.put_nowait, event)
