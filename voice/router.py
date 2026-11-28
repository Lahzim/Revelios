"""Voice endpoints. STUB by the integrator; owner from now on: P1.

P1 implements /voice/token: create a short-lived Realtime token on the server (the real key never
reaches the browser) and return it. Check the current OpenAI Realtime docs for the exact call.
"""
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from db import store

router = APIRouter(prefix="/voice", tags=["voice (P1)"])


class LatencyIn(BaseModel):  # PROVISIONAL
    session_id: str
    turn_idx: int
    ms: float
    path: str = "realtime"


@router.post("/token")
def token() -> dict:
    if os.getenv("MOCK", "0") == "1":
        return {"token": "mock-token", "model": os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1-mini")}
    raise HTTPException(501, "P1: implement short-lived Realtime token here")


@router.post("/latency")
def latency(body: LatencyIn) -> dict:
    store.log_latency(body.session_id, body.turn_idx, body.ms, body.path)
    return {"ok": True}
