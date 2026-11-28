"""Voice endpoints. STUB by the integrator; owner from now on: P1.

P1 implements /voice/token: create a short-lived Realtime token on the server (the real key never
reaches the browser) and return it. Check the current OpenAI Realtime docs for the exact call.
"""
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

import llm
from db import store
from engine import core
from engine.router import authorize_session

router = APIRouter(prefix="/voice", tags=["voice (P1)"])


class LatencyIn(BaseModel):  # PROVISIONAL
    session_id: str
    turn_idx: int
    ms: float
    path: str = "realtime"


class RealtimeIn(BaseModel):
    session_id: str
    sdp: str


@router.get("/demo", include_in_schema=False)
def demo() -> FileResponse:
    return FileResponse(Path(__file__).with_name("demo.html"), headers={"Cache-Control": "no-store"})


@router.post("/realtime")
def realtime(body: RealtimeIn, request: Request) -> dict:
    """Exchange WebRTC SDP on the server; do not expose the OpenAI key."""
    authorize_session(request, body.session_id)
    if os.getenv("MOCK", "0") == "1":
        raise HTTPException(503, "Realtime voice is disabled in MOCK mode; no network call was made")
    origin = request.headers.get("origin")
    allowed = {str(request.base_url).rstrip("/"), os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")}
    if origin and origin not in allowed:
        raise HTTPException(403, "Origin not allowed")
    if not body.sdp.strip() or len(body.sdp) > 65536:
        raise HTTPException(400, "Invalid SDP offer")
    try:
        session = core.get_session(body.session_id)
    except KeyError as exc:
        raise HTTPException(404, "unknown session") from exc
    if session["mode"] != "voice":
        raise HTTPException(400, "Session is not in voice mode")
    with session["lock"]:
        if session["closed"] or session.get("call_pending") or session.get("call_id"):
            raise HTTPException(409, "Session is closed or already has a voice call")
        session["call_pending"] = True
    try:
        answer, call_id = llm.create_call(body.sdp, core.patient_instructions(body.session_id), session["voice"],
                                          include_call_id=True)
    except llm.ModelError as exc:
        with session["lock"]:
            session["call_pending"] = False
        raise HTTPException(502, str(exc)) from exc
    except Exception:
        with session["lock"]:
            session["call_pending"] = False
        raise
    with session["lock"]:
        session["call_pending"] = False
        closed = session["closed"]
        session["call_id"] = call_id
    if closed:
        cleanup = core.cleanup_call(session)
        store.update_voice_cleanup(body.session_id, cleanup)
        raise HTTPException(409, "Session ended while voice connection was being created")
    return {"sdp": answer, "model": llm.MODEL}


@router.post("/token")
def token() -> dict:
    if os.getenv("MOCK", "0") == "1":
        return {"token": "mock-token", "model": os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1-mini")}
    raise HTTPException(501, "P1: implement short-lived Realtime token here")


@router.post("/latency")
def latency(body: LatencyIn, request: Request) -> dict:
    authorize_session(request, body.session_id)
    store.log_latency(body.session_id, body.turn_idx, body.ms, body.path)
    return {"ok": True}
