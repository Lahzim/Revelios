"""Post-interview formative assessment and progress. Owner: P3."""
from threading import Lock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import store
from engine import core

from grader.assessment import assess, capture

_session_locks = [Lock() for _ in range(64)]

router = APIRouter(tags=["grader (P3)"])


class EndIn(BaseModel):  # PROVISIONAL
    diagnosis: str = ""
    reflection: dict[str, str] = Field(default_factory=dict)  # question -> answer


@router.post("/sessions/{session_id}/end")
def end_session(session_id: str, body: EndIn) -> dict:
    with _session_locks[hash(session_id) % len(_session_locks)]:
        previous = store.get_report(session_id)
        if previous is not None:
            return previous
        try:
            session = core.get_session(session_id)
        except KeyError:
            raise HTTPException(404, "unknown session")
        token = store.claim_assessment(session_id)
        if token is None:
            raise HTTPException(409, "Assessment is already running for this session.")
        try:
            previous = store.get_report(session_id)
            if previous is not None:
                return previous
            snapshot = store.freeze_assessment(session_id, capture(session))
            report = assess(snapshot)
            report.update(diagnosis_given=body.diagnosis, diagnosis_correct=None, reflection=body.reflection,
                          covered=[], missed=[], stub=snapshot["mock"],
                          feedback=("Demo session. No measured scores." if snapshot["mock"] else
                                    "See the criterion feedback." if report["status"] == "assessed" else
                                    "Assessment requires review."))
            if "provider_unavailable" in report["reason_codes"]:
                raise HTTPException(503, "Assessment provider unavailable. Retry this completed session.")
            return store.publish_assessment(session_id, report)
        finally:
            store.release_assessment(session_id, token)


@router.get("/students/{student_id}/progress")
def progress(student_id: str) -> dict:
    reports = store.get_student_reports(student_id)
    history = []
    for report in reports:
        entry = {"session_id": report["session_id"], "covered": len(report.get("covered", []))}
        if "criteria" in report:
            entry.update(status=report["status"], mock=report["mock"], covered=None)
        history.append(entry)
    return {"student_id": student_id, "sessions": len(reports), "history": history}
