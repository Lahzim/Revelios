"""Post-interview formative assessment and progress. Owner: P3."""

import os
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import llm
from db import store
from engine import core
from grader.assessment import assess, capture
from grader.coaching import compare, debrief
from grader.lab import router as lab_router

_session_locks = [Lock() for _ in range(64)]

router = APIRouter(tags=["grader (P3)"])
router.include_router(lab_router)
_WEB = Path(__file__).resolve().parents[1] / "web"


class EndIn(BaseModel):  # PROVISIONAL
    diagnosis: str = ""
    reflection: dict[str, str] = Field(default_factory=dict)  # question -> answer
    transcript_complete: bool | None = None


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
            with session["lock"]:
                session["closed"] = True
                call_id = session.pop("call_id", None)
                pending = bool(session.get("call_pending"))
                context = capture(session)
                if body.transcript_complete is not None:
                    context["transcript_complete"] = body.transcript_complete
                snapshot = store.freeze_assessment(session_id, context)
            cleanup = "pending" if pending else "unavailable" if session["mode"] == "voice" else "not_applicable"
            if call_id:
                cleanup = "requested" if llm.hangup_call(call_id) else "failed"
            unlocks = [item for item in store.get_unlocks(session_id) if item["fact_id"]]
            report = assess(snapshot)
            report.update(
                diagnosis_given=body.diagnosis,
                diagnosis_correct=None,
                reflection=body.reflection,
                covered=[
                    {"fact_id": item["fact_id"], "stage": item["stage"], "evidence": "gate", "certain": False}
                    for item in unlocks
                ],
                missed=[],
                coverage_status="partial_uncertain" if unlocks else "unavailable",
                transcript_complete=snapshot.get("transcript_complete"),
                voice_cleanup=cleanup,
                stub=snapshot["mock"],
                feedback=(
                    "Demo session. No measured scores."
                    if snapshot["mock"]
                    else "See the criterion feedback."
                    if report["status"] == "assessed"
                    else "Assessment requires review."
                ),
            )
            if {"provider_unavailable", "provider_timeout", "provider_output_limit", "provider_incomplete_response"} & set(report["reason_codes"]):
                raise HTTPException(503, "Assessment provider unavailable. Retry this completed session.")
            return store.publish_assessment(session_id, report)
        finally:
            store.release_assessment(session_id, token)


@router.get("/students/{student_id}/progress")
def progress(student_id: str) -> dict:
    reports = store.get_student_reports(student_id)
    history = []
    for report in reports:
        coverage = report.get("coverage_status", "unavailable")
        entry = {
            "session_id": report["session_id"],
            "covered": len(report.get("covered", [])) if coverage == "partial_uncertain" else None,
            "coverage_status": coverage,
        }
        if "criteria" in report:
            entry.update(status=report["status"], mock=report["mock"], covered=None)
        history.append(entry)
    return {"student_id": student_id, "sessions": len(reports), "history": history}


def _completed(session_id: str) -> tuple[dict, dict]:
    record = store.get_session_record(session_id)
    if record is None:
        raise HTTPException(404, "Unknown session")
    report = store.get_report(session_id)
    snapshot = store.get_assessment_input(session_id)
    if record["ended_at"] is None or report is None or snapshot is None:
        raise HTTPException(409, "Finish this interview before opening its evidence review.")
    return snapshot, report


@router.get("/coach", include_in_schema=False)
def coach_page():
    return FileResponse(_WEB / "coach.html")


@router.get("/coach/assets/{filename}", include_in_schema=False)
def coach_asset(filename: str):
    if filename not in {"coach.css", "coach.js"}:
        raise HTTPException(404, "Unknown asset")
    return FileResponse(_WEB / filename)


@router.get("/coach/config")
def coach_config() -> dict:
    capabilities = getattr(core, "practice_capabilities", None)
    if capabilities is not None:
        return capabilities()
    return {
        "mock": os.getenv("MOCK") == "1",
        "can_start": False,
        "can_retry": False,
        "start_reason": "A reviewed patient engine is required to start an interview. You can open a completed session.",
        "retry_reason": "The patient engine in this checkout has no moment-restoration interface.",
    }


@router.get("/sessions/{session_id}/debrief")
def session_debrief(session_id: str) -> dict:
    snapshot, report = _completed(session_id)
    return {**debrief(snapshot, report), "reflection": store.get_reflection(session_id) or report.get("reflection", {})}


@router.post("/sessions/{session_id}/reflection")
def save_reflection(session_id: str, body: EndIn) -> dict:
    _completed(session_id)
    if len(body.reflection) > 10 or any(len(k) > 200 or len(v) > 2000 for k, v in body.reflection.items()):
        raise HTTPException(422, "Keep reflection to ten short answers of at most 2000 characters.")
    store.save_reflection(session_id, body.reflection)
    return {"session_id": session_id, "reflection": body.reflection}


@router.get("/sessions/{before_id}/compare/{after_id}")
def compare_attempts(before_id: str, after_id: str, criterion_id: str) -> dict:
    before = _completed(before_id)
    after = _completed(after_id)
    if store.get_session_record(before_id)["student_id"] != store.get_session_record(after_id)["student_id"]:
        raise HTTPException(409, "The attempts belong to different students.")
    return compare(*before, *after, criterion_id)
