"""Session + patient endpoints. STUB by the integrator; owner from now on: P2.

PROVISIONAL request/response models below. P2 replaces them with the models from contracts/ and
keeps the paths. Changing a path or field name = tell the team first.
"""
import asyncio
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from engine import core

router = APIRouter(tags=["engine (P2)"])


class CreateSessionIn(BaseModel):  # PROVISIONAL
    student_id: str = "demo-student"
    case_id: str = "chest_pain_01"
    persona_id: str = "klaus_downplayer"
    mode: str = "voice"  # voice | text | eval


class CreateSessionOut(BaseModel):  # PROVISIONAL
    session_id: str
    instructions: str
    voice: str


class RecallIn(BaseModel):  # PROVISIONAL
    topic: str


class TextIn(BaseModel):  # PROVISIONAL
    text: str


def _require(session_id: str) -> None:
    try:
        core.get_session(session_id)
    except KeyError:
        raise HTTPException(404, "unknown session")


@router.post("/sessions", response_model=CreateSessionOut)
def create_session(body: CreateSessionIn) -> CreateSessionOut:
    s = core.create_session(body.student_id, body.case_id, body.persona_id, body.mode)
    return CreateSessionOut(session_id=s["id"], instructions=core.patient_instructions(s["id"]), voice="cedar")


@router.post("/sessions/{session_id}/recall")
def recall(session_id: str, body: RecallIn) -> dict:
    _require(session_id)
    return core.recall(session_id, body.topic)


@router.post("/sessions/{session_id}/turn")
def student_turn(session_id: str, body: TextIn) -> dict:
    """Voice mode: P1 forwards the student's transcript here (trust rating happens here later)."""
    _require(session_id)
    core.record_student(session_id, body.text)
    return {"ok": True}


@router.post("/sessions/{session_id}/patient_turn")
def patient_turn(session_id: str, body: TextIn) -> dict:
    """Voice mode: P1 forwards the patient's spoken transcript here (consistency check happens here later)."""
    _require(session_id)
    core.record_patient(session_id, body.text)
    return {"ok": True}


@router.post("/sessions/{session_id}/text_turn")
def text_turn(session_id: str, body: TextIn) -> dict:
    """Text mode: student text in, patient text out."""
    _require(session_id)
    return core.text_turn(session_id, body.text)


@router.get("/sessions/{session_id}/events")
async def events(session_id: str) -> StreamingResponse:
    """SSE stream: unlock, trust, mood, transcript, flag, persona_update."""
    _require(session_id)
    q = core.subscribe(session_id)

    async def gen():
        yield "event: ready\ndata: {}\n\n"
        while True:
            try:
                ev = await asyncio.wait_for(q.get(), timeout=15)
                yield f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n"
            except asyncio.TimeoutError:
                yield ": keep-alive\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")
