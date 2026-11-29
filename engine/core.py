"""Shared patient session adapter using the existing case and persona profiles."""
import asyncio
import hashlib
import json
import logging
import threading
import uuid
from pathlib import Path
from typing import Any

import engine
import llm
from db import store
from engine import comfort

ROOT = Path(__file__).resolve().parent.parent
_SESSIONS: dict[str, dict[str, Any]] = {}
_QUEUES: dict[str, list[tuple[asyncio.Queue, asyncio.AbstractEventLoop]]] = {}
PERSONAS = {
    "patient_01": ("reserved.json", "cedar"),
    "patient_02": ("anxious.json", "coral"),
    "patient_03": ("friendly.json", "cedar"),
    "patient_04": ("skeptical.json", "cedar"),
    "reserved": ("reserved.json", "cedar"),
    "anxious": ("anxious.json", "coral"),
    "friendly": ("friendly.json", "cedar"),
    "skeptical": ("skeptical.json", "cedar"),
    # The scaffold used this provisional ID before the actual profiles existed.
    "klaus_downplayer": ("reserved.json", "cedar"),
    "reserved_downplayer": ("reserved.json", "cedar"),
    "anxious_talker": ("anxious.json", "coral"),
    "friendly_sociable": ("friendly.json", "cedar"),
    "skeptical_questioning": ("skeptical.json", "cedar"),
}
CASE_IDS = {"chest_pain_01", "chest_tightness_draft"}
TOPIC_ALIASES = {"chest pain": "complaint", "chest tightness": "complaint", "chest": "complaint",
                 "smoke": "smoking", "smoker": "smoking", "smoking history": "smoking"}


class SessionClosedError(Exception):
    pass


def create_session(student_id: str, case_id: str, persona_id: str, mode: str, *, track_comfort: bool = False) -> dict:
    if case_id not in CASE_IDS or persona_id not in PERSONAS or mode not in {"voice", "text", "eval"}:
        raise ValueError("Unknown case, persona, or session mode")
    filename, voice = PERSONAS[persona_id]
    persona = json.loads((ROOT / "personas" / filename).read_text(encoding="utf-8"))
    comfort_profile = persona.pop("comfort")
    case = engine.case_for_persona(engine.load_case(), persona)
    sid = uuid.uuid4().hex
    session = {"id": sid, "student_id": student_id, "case_id": case_id, "persona_id": persona_id,
               "mode": mode, "turn_idx": 0, "trust": 50.0, "unlocked": [],
               "case": case, "persona": persona, "voice": voice,
               "lock": threading.RLock(), "closed": False, "call_id": None}
    if track_comfort:
        session.update(comfort=comfort_profile["start"], distress_style=comfort_profile["distress"])
    identity = case.get("identity", {})
    store.start_session(sid, student_id, case_id, persona_id, mode,
                        identity.get("name"), identity.get("age"), persona.get("label"),
                        comfort_start=session.get("comfort"))
    _SESSIONS[sid] = session
    return session


def get_session(session_id: str) -> dict:
    return _SESSIONS[session_id]


def cleanup_call(session: dict) -> str:
    """Retain a failed call ID so a later end request can retry the hangup."""
    with session["lock"]:
        call_id = session.get("call_id")
        if not call_id:
            return "pending" if session.get("call_pending") else session.get("voice_cleanup", "unavailable" if session["mode"] == "voice" else "not_applicable")
        try:
            success = llm.hangup_call(call_id)
        except Exception as exc:
            logging.getLogger(__name__).warning("Realtime call cleanup failed: %s", type(exc).__name__)
            success = False
        if success:
            session.pop("call_id", None)
        session["voice_cleanup"] = "requested" if success else "failed"
        return session["voice_cleanup"]


def patient_instructions(session_id: str) -> str:
    session = get_session(session_id)
    instructions = engine.instructions(session["persona"], session["case"])
    state = comfort_state(session)
    if state:
        instructions += ("\nUse the latest system delivery direction for tone. Stay in your persona and react naturally "
                         "to the student's wording and audible delivery in context. Keep all case facts and disclosure "
                         "rules. Do not say stage directions or mention your comfort level. If the latest direction "
                         "says you are leaving, say the farewell instead of answering. Current delivery direction: "
                         + state["delivery_direction"])
    return instructions


def comfort_state(session: dict) -> dict:
    if "comfort" not in session:
        return {}
    value = session["comfort"]
    return {"comfort": value, "patient_left": value == comfort.DEPARTURE,
            "delivery_direction": comfort.direction(value, session["distress_style"],
                                                     change=session.get("comfort_change", 0))}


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


def record_student(session_id: str, text: str, turn_idx: int | None = None, *,
                   vocal_delivery: str | None = None, **metadata: Any) -> dict:
    session = get_session(session_id)
    with session["lock"]:
        if session["closed"]:
            raise SessionClosedError("session is closed; use transcript recovery for unsaved records")
        idx = None if metadata.get("association_status") == "unmatched" else (turn_idx if turn_idx is not None else session["turn_idx"] + 1)
        if idx is not None:
            session["turn_idx"] = max(session["turn_idx"], idx)
        turn_id = store.log_turn(session_id, idx, "student", text, **metadata)
        value = session.get("comfort")
        if (value is not None and value > comfort.DEPARTURE and not session.get("voice_stopped")
                and idx is not None and metadata.get("delivery_status") == "final" and text.strip()
                and store.comfort_for_turn(session_id, turn_id) is None):
            recent = [turn for turn in store.get_turns(session_id) if turn["id"] < turn_id][-4:]
            reaction = comfort.rate(value, session["persona"], recent, text, session_id,
                                    vocal_delivery=vocal_delivery if session["mode"] == "voice" else None)
            updated = comfort.next_value(value, reaction)
            store.log_comfort(session_id, turn_id, value, updated, reaction)
            session.update(comfort=updated, comfort_change=updated - value)
        state = comfort_state(session)
    emit(session_id, {"type": "transcript", "role": "student", "text": text})
    return state


def record_patient(session_id: str, text: str, turn_idx: int | None = None, **metadata: Any) -> None:
    session = get_session(session_id)
    with session["lock"]:
        if session["closed"]:
            raise SessionClosedError("session is closed; use transcript recovery for unsaved records")
        idx = None if metadata.get("association_status") == "unmatched" else (turn_idx if turn_idx is not None else session["turn_idx"])
        store.log_turn(session_id, idx, "patient", text, **metadata)
    emit(session_id, {"type": "transcript", "role": "patient", "text": text})


def text_turn(session_id: str, student_text: str, event_id: str | None = None) -> dict:
    """Use the same patient prompt and saved conversation for the one text path."""
    session = get_session(session_id)
    with session["lock"]:
        if session["closed"]:
            raise SessionClosedError("session is closed")
        reply_id = "text-reply:" + hashlib.sha256(event_id.encode()).hexdigest() if event_id else None
        existing = store.get_turn_by_event_id(session_id, event_id) if event_id else None
        if existing and (existing["role"] != "student" or existing["text"] != student_text):
            raise ValueError("event_id already belongs to a different message")
        previous_reply = store.get_turn_by_event_id(session_id, reply_id) if reply_id else None
        if previous_reply:
            return {"patient_text": previous_reply["text"], "unlocked": None, "stage": "none", "trust": session["trust"],
                    "turn_idx": previous_reply["idx"], **comfort_state(session)}
        if session.get("comfort") == comfort.DEPARTURE and not existing:
            raise SessionClosedError("The patient has left this interview.")
        if existing and any(turn["id"] > existing["id"] for turn in store.get_turns(session_id)):
            raise ValueError("Cannot retry an earlier question after later turns; submit it as a new question")
        if not existing:
            record_student(session_id, student_text, source="typed", delivery_status="final", association_status="matched", event_id=event_id)
            existing = store.get_turn_by_event_id(session_id, event_id) if event_id else None
        elif "comfort" in session and store.comfort_for_turn(session_id, existing["id"]) is None:
            # The transcript may have committed before the comfort write failed.
            record_student(session_id, student_text, existing["idx"], source="typed", delivery_status="final",
                           association_status="matched", event_id=event_id)
        state = comfort_state(session)
        if state.get("patient_left"):
            answer = comfort.FAREWELL
        else:
            messages = [{"role": "system", "content": patient_instructions(session_id)}]
            messages.extend({"role": "user" if turn["role"] == "student" else "assistant", "content": turn["text"]}
                            for turn in store.get_turns(session_id))
            answer = llm.complete(messages, purpose="patient", session_id=session_id)
        turn_idx = existing["idx"] if existing else session["turn_idx"]
        record_patient(session_id, answer, turn_idx=turn_idx, source="typed", delivery_status="final", association_status="matched", event_id=reply_id)
        return {"patient_text": answer, "unlocked": None, "stage": "none", "trust": session["trust"],
                "turn_idx": turn_idx, **state}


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
