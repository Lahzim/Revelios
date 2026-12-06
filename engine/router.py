"""Session + patient endpoints. STUB by the integrator; owner from now on: P2.

PROVISIONAL request/response models below. P2 replaces them with the models from contracts/ and
keeps the paths. Changing a path or field name = tell the team first.
"""
import asyncio
import hmac
import json
import os
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from engine import core
from engine.teachers import Name, router as teacher_router
import llm
from db import store

router = APIRouter(tags=["engine (P2)"])
router.include_router(teacher_router)


class CreateSessionIn(BaseModel):  # PROVISIONAL
    student_id: str = "demo-student"
    case_id: str = "chest_pain_01"
    persona_id: str = "klaus_downplayer"
    mode: str = "voice"  # voice | text | eval
    track_comfort: bool = False


class CreateSessionOut(BaseModel):  # PROVISIONAL
    session_id: str
    instructions: str
    voice: str


class RecallIn(BaseModel):  # PROVISIONAL
    topic: str


class TextIn(BaseModel):  # PROVISIONAL
    text: str
    turn_idx: int | None = Field(default=None, ge=1, le=100000)
    occurred_at: datetime | None = None
    source: Literal["voice", "typed", "unknown"] = "unknown"
    delivery_status: Literal["final", "generated_unverified", "interrupted", "unverified"] = "unverified"
    association_status: Literal["matched", "unmatched"] = "matched"
    event_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("occurred_at")
    @classmethod
    def timezone_required(cls, value):
        if value is not None and value.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        return value

    def metadata(self) -> dict:
        occurred = self.occurred_at.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z") if self.occurred_at else None
        return {"occurred_at": occurred, "source": self.source, "delivery_status": self.delivery_status,
                "association_status": self.association_status, "event_id": self.event_id}


class TranscriptFragmentIn(TextIn):
    role: Literal["student", "patient"]


class StudentTurnIn(TextIn):
    vocal_delivery: Literal["warm", "dismissive"] | None = None


def _require(session_id: str) -> None:
    try:
        core.get_session(session_id)
    except KeyError:
        raise HTTPException(404, "unknown session")


def authorize_student(request: Request, student_id: str) -> None:
    """Local-only by default. Shared deployments must provision per-student tokens."""
    configured = os.getenv("MEDLEARN_STUDENT_TOKENS")
    if configured is not None:
        try:
            tokens = json.loads(configured)
            if (not isinstance(tokens, dict) or not tokens or
                not all(isinstance(k, str) and k and isinstance(v, str) and len(v) >= 16 for k, v in tokens.items()) or
                len(set(tokens.values())) != len(tokens)):
                raise ValueError()
        except (ValueError, TypeError):
            raise HTTPException(503, "Invalid student token configuration")
        expected = tokens.get(student_id)
        supplied = request.headers.get("X-Medlearn-Token", "")
        if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
            raise HTTPException(403, "Invalid student credentials")
    elif os.getenv("MEDLEARN_PUBLIC_DEMO", "0") == "1":
        # Opt-in hosted demo: anonymous students are accepted. Anyone with the URL can spend the API key.
        return
    else:
        host = request.headers.get("host", "")
        match = re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?", host, re.IGNORECASE)
        origin = request.headers.get("origin")
        if (not request.client or request.client.host not in {"127.0.0.1", "::1"} or not match or
            (match.group(1) is not None and not 1 <= int(match.group(1)) <= 65535) or
            (origin and origin.lower() != f"{request.url.scheme}://{host}".lower())):
            raise HTTPException(403, "Local access requires a loopback peer and host; configure student tokens for shared access")


def authorize_session(request: Request, session_id: str) -> dict:
    session = store.get_session_record(session_id)
    if not session:
        raise HTTPException(404, "unknown session")
    authorize_student(request, session["student_id"])
    return session


@router.post("/sessions", response_model=CreateSessionOut)
def create_session(body: CreateSessionIn, request: Request) -> CreateSessionOut:
    authorize_student(request, body.student_id)
    try:
        s = core.create_session(body.student_id, body.case_id, body.persona_id, body.mode,
                                track_comfort=body.track_comfort)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    # Keep the provisional field for compatibility, but never send hidden case facts to the learner.
    return CreateSessionOut(session_id=s["id"], instructions="", voice=s["voice"])


@router.post("/sessions/{session_id}/recall")
def recall(session_id: str, body: RecallIn, request: Request) -> dict:
    authorize_session(request, session_id)
    _require(session_id)
    # There is no authenticated trusted-tool caller yet. The voice model uses a direct prompt,
    # so exposing this route would allow a learner to retrieve hidden case details.
    if os.getenv("MOCK", "0") != "1":
        raise HTTPException(403, "Recall is unavailable to browser clients until trusted caller authentication exists")
    return core.recall(session_id, body.topic)


@router.post("/sessions/{session_id}/turn")
def student_turn(session_id: str, body: StudentTurnIn, request: Request) -> dict:
    """Save the student's transcript and record optional comfort feedback."""
    authorize_session(request, session_id)
    _require(session_id)
    try:
        state = core.record_student(session_id, body.text, body.turn_idx,
                                    vocal_delivery=body.vocal_delivery if body.source == "voice" else None,
                                    **body.metadata())
    except (ValueError, core.SessionClosedError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True, **state}


@router.post("/sessions/{session_id}/patient_turn")
def patient_turn(session_id: str, body: TextIn, request: Request) -> dict:
    """Voice mode: P1 forwards the patient's spoken transcript here (consistency check happens here later)."""
    authorize_session(request, session_id)
    _require(session_id)
    try:
        departing = core.record_patient(session_id, body.text, body.turn_idx, **body.metadata())
    except (ValueError, core.SessionClosedError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True, "patient_left": departing}


@router.post("/sessions/{session_id}/transcript_fragment")
def transcript_fragment(session_id: str, body: TranscriptFragmentIn, request: Request) -> dict:
    """Retain an unassociated fragment without presenting it as a matched turn."""
    authorize_session(request, session_id)
    metadata = body.metadata()
    metadata["association_status"] = "unmatched"
    record = core.record_student if body.role == "student" else core.record_patient
    _require(session_id)
    try:
        record(session_id, body.text, None, **metadata)
    except (ValueError, core.SessionClosedError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}


@router.post("/sessions/{session_id}/transcript_recovery")
def transcript_recovery(session_id: str, body: TranscriptFragmentIn, request: Request) -> dict:
    authorize_session(request, session_id)
    if not body.event_id:
        raise HTTPException(422, "event_id is required for recovery")
    try:
        store.log_turn(session_id, body.turn_idx, body.role, body.text, recovered=True, **body.metadata())
    except (ValueError, core.SessionClosedError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}


@router.post("/sessions/{session_id}/text_turn")
def text_turn(session_id: str, body: TextIn, request: Request) -> dict:
    """Text mode: student text in, patient text out."""
    authorize_session(request, session_id)
    _require(session_id)
    try:
        return core.text_turn(session_id, body.text, body.event_id)
    except (ValueError, core.SessionClosedError) as exc:
        raise HTTPException(409, str(exc)) from exc
    except llm.ModelError as exc:
        raise HTTPException(502, str(exc)) from exc


def _utc(value: str | None) -> str | None:
    # SQLite's legacy datetime('now') values are UTC without a timezone marker.
    if value and len(value) == 19 and value[10] == " ":
        return value.replace(" ", "T") + "Z"
    return value


@router.get("/sessions/{session_id}/conversation")
def conversation(session_id: str, request: Request) -> dict:
    session = authorize_session(request, session_id)
    report = store.get_report(session_id) or {}
    return {"format_version": 1,
            "session": {"id": session["id"], "student": {"id": session["student_id"]},
                        "patient": {"name": session["patient_name"], "age": session["patient_age"]},
                        "case_id": session["case_id"], "mode": session["mode"],
                        "started_at": _utc(session["started_at"]), "ended_at": _utc(session["ended_at"]),
                        "transcript_complete": report.get("transcript_complete")},
            # Comfort trajectory (None when comfort was off). The persona is deliberately NOT exported:
            # students may download this, and tests/test_persona_privacy.py keeps the persona hidden from them.
            "comfort": store.get_comfort_history(session_id, session.get("comfort_start")),
            "timestamp_note": "occurred_at is when the transcript event was received, not necessarily when speech occurred; unmatched fragment placement is approximate",
            "messages": [{"id": t["id"], "event_id": t["event_id"], "turn_index": t["idx"], "speaker": t["role"], "text": t["text"],
                          "occurred_at": _utc(t["occurred_at"]), "recorded_at": _utc(t["recorded_at"] or t["t"]),
                          "source": t["source"] or "unknown", "delivery_status": t["delivery_status"] or "unverified",
                          "association_status": t["association_status"] or "unknown"}
                         for t in store.get_conversation_turns(session_id)]}


@router.get("/students/{student_id}/sessions")
def student_sessions(student_id: str, request: Request) -> dict:
    authorize_student(request, student_id)
    sessions = store.get_student_sessions(student_id)
    return {"student_id": student_id, "sessions": [{k: v for k, v in session.items() if k not in {"persona_id", "persona_label"}} for session in sessions]}


@router.get("/sessions/{session_id}/events")
async def events(session_id: str, request: Request) -> StreamingResponse:
    """SSE stream: unlock, trust, mood, transcript, flag, persona_update."""
    authorize_session(request, session_id)
    _require(session_id)
    q = core.subscribe(session_id)

    async def gen():
        try:
            yield "event: ready\ndata: {}\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            core.unsubscribe(session_id, q)

    return StreamingResponse(gen(), media_type="text/event-stream")

class EnrollmentIn(BaseModel):
    display_name: Name
    class_code: str = Field(min_length=1, max_length=32)


@router.get("/students/{student_id}/class")
def student_class(student_id: str, request: Request) -> dict:
    authorize_student(request, student_id)
    return {"enrollment": store.enrollment(student_id), "patients": store.class_patients(student_id)}


@router.put("/students/{student_id}/class")
def join_class(student_id: str, body: EnrollmentIn, request: Request) -> dict:
    authorize_student(request, student_id)
    if not store.enroll(student_id, body.display_name, body.class_code.strip().upper()):
        raise HTTPException(404, "That class code was not found.")
    return {"enrollment": store.enrollment(student_id)}


@router.delete("/students/{student_id}/class")
def leave_class(student_id: str, request: Request) -> dict:
    authorize_student(request, student_id)
    store.leave_class(student_id)
    return {"enrollment": None}
