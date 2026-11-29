"""Post-interview formative assessment and progress. Owner: P3."""

import os
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import llm  # noqa: F401 - Retain the shared module alias for integration instrumentation.
from db import store
from engine import core
from engine.router import authorize_session, authorize_student
from grader.assessment import assess, capture, fingerprint
from grader.coaching import compare, debrief
from grader.lab import router as lab_router
from grader.scoring import summarize
from grader.status import processing_status

_session_locks = [Lock() for _ in range(64)]

router = APIRouter(tags=["grader (P3)"])
router.include_router(lab_router)
_WEB = Path(__file__).resolve().parents[1] / "web"


class EndIn(BaseModel):  # PROVISIONAL
    diagnosis: str = ""
    reflection: dict[str, str] = Field(default_factory=dict)  # question -> answer
    transcript_complete: bool | None = None


def _student_report(report: dict) -> dict:
    return {k: v for k, v in report.items() if k not in {"persona_id", "persona_version", "persona_label"}}


def _mark_incomplete(session_id: str, report: dict, body: EndIn) -> dict:
    if body.transcript_complete is False and report.get("transcript_complete") is not False:
        return store.mark_report_incomplete(session_id) or report
    return report


def _can_retry_rejected_request(report: dict | None) -> bool:
    return bool(report and "provider_request_rejected" in report.get("reason_codes", []))


@router.post("/sessions/{session_id}/end")
def end_session(session_id: str, body: EndIn, request: Request, retry_provider_failure: bool = False) -> dict:
    record = authorize_session(request, session_id)
    with _session_locks[hash(session_id) % len(_session_locks)]:
        previous = store.get_report(session_id)
        if previous is not None and not (retry_provider_failure and _can_retry_rejected_request(previous)):
            try:
                session = core.get_session(session_id)
            except KeyError:
                session = None
            if session is not None and session.get("call_id"):
                cleanup = core.cleanup_call(session)
                store.update_voice_cleanup(session_id, cleanup)
                previous = store.get_report(session_id)
            return _student_report(_mark_incomplete(session_id, previous, body))
        try:
            session = core.get_session(session_id)
        except KeyError:
            session = None
        if session is None and store.get_assessment_input(session_id) is None:
            raise HTTPException(404, "No live session or frozen assessment input is available")
        if session is not None:
            with session["lock"]:
                session["closed"] = True
            # Failed hangups retain their ID for a later retry while the server is running.
            cleanup = core.cleanup_call(session)
        else:
            cleanup = "unavailable" if record["mode"] == "voice" else "not_applicable"
        token = store.claim_assessment(session_id)
        if token is None:
            raise HTTPException(409, "Assessment is already running for this session.")
        try:
            previous = store.get_report(session_id)
            retrying = retry_provider_failure and _can_retry_rejected_request(previous)
            if previous is not None and not retrying:
                return _student_report(_mark_incomplete(session_id, previous, body))
            snapshot = store.get_assessment_input(session_id)
            if snapshot is None and session is not None:
                with session["lock"]:
                    context = capture(session)
                    if body.transcript_complete is not None:
                        context["transcript_complete"] = body.transcript_complete
                    context["end_request"] = {"diagnosis": body.diagnosis, "reflection": body.reflection}
                    context["voice_cleanup"] = cleanup
                    snapshot = store.freeze_assessment(session_id, context)
            if snapshot is None:
                raise HTTPException(404, "No frozen assessment input is available")
            if session is None and snapshot.get("voice_cleanup") in {"requested", "not_applicable"}:
                cleanup = snapshot["voice_cleanup"]
            end_request = snapshot.get("end_request")
            if not isinstance(end_request, dict):
                end_request = {"diagnosis": body.diagnosis, "reflection": body.reflection}
                submission_source = "retry_request" if session is None else "current_request"
            else:
                submission_source = "frozen_snapshot"
            unlocks = [item for item in store.get_unlocks(session_id) if item["fact_id"]]
            latest_record = store.get_session_record(session_id)
            incomplete = body.transcript_complete is False or snapshot.get("transcript_complete") is False or bool(latest_record and latest_record.get("assessment_stale"))
            assessment_input = {**snapshot, "transcript_complete": False} if incomplete else snapshot
            report = assess(assessment_input)
            if assessment_input is not snapshot and "input_sha256" in report:
                # The frozen input stays immutable; this result reflects a later conservative completeness signal.
                report["input_sha256"] = fingerprint(snapshot)
            report.update(
                diagnosis_given=end_request.get("diagnosis", ""),
                diagnosis_correct=None,
                reflection=end_request.get("reflection", {}),
                submission_details_source=submission_source,
                covered=[
                    {"fact_id": item["fact_id"], "stage": item["stage"], "evidence": "gate", "certain": False}
                    for item in unlocks
                ],
                missed=[],
                coverage_status="partial_uncertain" if unlocks else "unavailable",
                transcript_complete=False if incomplete else snapshot.get("transcript_complete"),
                voice_cleanup=session.get("voice_cleanup", cleanup) if session is not None else cleanup,
                comfort=store.get_comfort_history(session_id, record.get("comfort_start")),
                stub=snapshot["mock"],
                feedback=(
                    "Demo session. No measured scores."
                    if snapshot["mock"]
                    else "See the criterion feedback."
                    if report["status"] == "assessed"
                    else "Assessment requires review."
                ),
            )
            # Transient or fixable provider problems are not saved, so the session can be graded again
            # (a saved failure would show the provisional default forever).
            if {"provider_unavailable", "provider_timeout", "provider_output_limit", "provider_incomplete_response",
                    "provider_rate_limited", "provider_authentication_failed"} & set(report["reason_codes"]):
                raise HTTPException(503, "Assessment provider unavailable. Retry this completed session.")
            if retrying:
                scores = summarize(snapshot, report, practice_grade=True)["criterion_percentages"]
                if not any(score is not None for score in scores.values()):
                    raise HTTPException(503, "The retry did not produce any validated criterion scores. The provisional result is still saved.")
            published = store.publish_assessment(session_id, report, replace_rejected_request=retrying)
            # A call can finish its delayed setup between building and publishing the report.
            if session is not None:
                with session["lock"]:
                    latest_cleanup = session.get("voice_cleanup")
            else:
                latest_cleanup = None
            if latest_cleanup and published.get("voice_cleanup") != latest_cleanup:
                store.update_voice_cleanup(session_id, latest_cleanup)
                published = store.get_report(session_id)
            return _student_report(published)
        finally:
            store.release_assessment(session_id, token)


@router.get("/students/{student_id}/progress")
def progress(student_id: str, request: Request) -> dict:
    authorize_student(request, student_id)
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


@router.get("/students/{student_id}/practice-progress")
def practice_progress(student_id: str, request: Request) -> dict:
    authorize_student(request, student_id)
    total, rows = store.get_practice_attempts(student_id, limit=50)
    return {"student_id": student_id, "total": total, "attempts": [_practice_attempt(row) for row in rows]}


def _practice_attempt(row: dict) -> dict:
    snapshot, report = row["snapshot"], row["report"]
    processing = bool(row["processing"] and report is None)
    demo = bool((snapshot or {}).get("mock") or (report or {}).get("mock") or (report or {}).get("stub"))
    grading = None
    if snapshot is not None and row["ended_at"] and not processing and not demo:
        grading = summarize(snapshot, report if report is not None else _interrupted_feedback(snapshot), practice_grade=True)
    status = ("processing" if processing else "demo" if demo else
              grading["status"] if grading is not None else "unavailable")
    comfort = None
    if row["comfort_start"] is not None:
        end = row["comfort_end"] if row["comfort_end"] is not None else row["comfort_start"]
        comfort = {"start": row["comfort_start"], "end": end, "patient_left": bool(row["patient_left"])}
    return {
        "session_id": row["id"], "patient_name": row["patient_name"], "mode": row["mode"],
        "finished_at": row["finished_at"],
        "has_feedback": bool(snapshot is not None and row["ended_at"]), "status": status,
        "percentage": grading["percentage"] if grading else None,
        "sections": [{key: section[key] for key in ("id", "percentage", "status")}
                     for section in grading["sections"]] if grading else [],
        "comfort": comfort,
    }


def _completed(session_id: str, request: Request) -> tuple[dict, dict]:
    record = authorize_session(request, session_id)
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
def session_debrief(session_id: str, request: Request) -> dict:
    record = authorize_session(request, session_id)
    snapshot = store.get_assessment_input(session_id)
    report = store.get_report(session_id)
    if record["ended_at"] is None or snapshot is None:
        raise HTTPException(409, "Finish this interview before opening its evidence review.")
    if report is None:
        if session_id in store.active_assessment_ids():
            raise HTTPException(409, "Assessment is still running for this interview.")
        # A provider interruption leaves the frozen attempt retryable. This
        # temporary view gives it a provisional grade without publishing a report.
        report = _interrupted_feedback(snapshot)
    return _student_report({
        **debrief(snapshot, report, practice_grade=True),
        "patient": {"name": record.get("patient_name"), "age": record.get("patient_age")},
        "comfort": store.get_comfort_history(session_id, record.get("comfort_start")),
        "reflection": store.get_reflection(session_id) or report.get("reflection", {}),
    })


def _interrupted_feedback(snapshot: dict) -> dict:
    end_request = snapshot.get("end_request") or {}
    return {
        "status": "unable_to_assess", "mock": bool(snapshot.get("mock")),
        "reason_codes": ["assessment_interrupted"], "criteria": {}, "integrity_flags": [],
        "strengths": [], "actions": [], "transcript_complete": snapshot.get("transcript_complete"),
        "diagnosis_given": end_request.get("diagnosis", ""), "reflection": end_request.get("reflection", {}),
    }


@router.get("/sessions/{session_id}/assessment-status")
def session_assessment_status(session_id: str, request: Request) -> dict:
    record = authorize_session(request, session_id)
    snapshot = store.get_assessment_input(session_id)
    report = store.get_report(session_id)
    if snapshot is not None and report is not None:
        return debrief(snapshot, report, practice_grade=True)["processing"]
    active = session_id in store.active_assessment_ids()
    if snapshot is not None and record["ended_at"] is not None and not active:
        return debrief(snapshot, _interrupted_feedback(snapshot), practice_grade=True)["processing"]
    completed = [stage["stage"] for stage in store.get_assessment_trace(session_id)
                 if isinstance(stage["output"], dict) and not stage["output"].get("error_type")]
    return processing_status(snapshot, report, completed, active=active)


@router.post("/sessions/{session_id}/reflection")
def save_reflection(session_id: str, body: EndIn, request: Request) -> dict:
    _completed(session_id, request)
    if len(body.reflection) > 10 or any(len(k) > 200 or len(v) > 2000 for k, v in body.reflection.items()):
        raise HTTPException(422, "Keep reflection to ten short answers of at most 2000 characters.")
    store.save_reflection(session_id, body.reflection)
    return {"session_id": session_id, "reflection": body.reflection}


@router.get("/sessions/{before_id}/compare/{after_id}")
def compare_attempts(before_id: str, after_id: str, criterion_id: str, request: Request) -> dict:
    before = _completed(before_id, request)
    after = _completed(after_id, request)
    if store.get_session_record(before_id)["student_id"] != store.get_session_record(after_id)["student_id"]:
        raise HTTPException(409, "The attempts belong to different students.")
    return compare(*before, *after, criterion_id)
