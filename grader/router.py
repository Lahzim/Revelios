"""End of session + progress. Owner: P3.

PROVISIONAL models; P2's contracts replace them later (paths stay).
The report is still a stub: coverage = facts that came out through the gate, marked 'uncertain'
because an unlock alone does not prove the topic was asked or spoken.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import store
from engine import core

router = APIRouter(tags=["grader (P3)"])


class EndIn(BaseModel):  # PROVISIONAL
    diagnosis: str = ""
    reflection: dict[str, str] = Field(default_factory=dict)  # question -> answer


@router.post("/sessions/{session_id}/end")
def end_session(session_id: str, body: EndIn) -> dict:
    try:
        s = core.get_session(session_id)
    except KeyError:
        raise HTTPException(404, "unknown session")
    store.end_session(session_id)
    unlocks = [u for u in store.get_unlocks(session_id) if u["fact_id"]]
    report = {
        "session_id": session_id,
        "case_id": s["case_id"],
        "diagnosis_given": body.diagnosis,
        "diagnosis_correct": None,          # TODO(P3): compare with the case's correct diagnosis
        "covered": [{"fact_id": u["fact_id"], "stage": u["stage"], "evidence": "gate", "certain": False}
                    for u in unlocks],
        "missed": [],                       # TODO(P3): key facts list minus covered
        "reflection": body.reflection,
        "feedback": "[stub] Feedback will appear here.",
        "stub": True,
    }
    store.save_report(session_id, report)
    return report


@router.get("/students/{student_id}/progress")
def progress(student_id: str) -> dict:
    reports = store.get_student_reports(student_id)
    return {"student_id": student_id, "sessions": len(reports),
            "history": [{"session_id": r["session_id"], "covered": len(r.get("covered", []))} for r in reports]}
