"""Teacher-only access to published patients and opt-in class activity."""
from typing import Annotated, Literal
import os
import re
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from db import store

router = APIRouter(prefix="/teacher", tags=["teacher"])
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def current_teacher(request: Request) -> dict:
    # Shared deployments use provisioned credentials. The keyless UI is local only.
    key = request.headers.get("X-Teacher-Key")
    if key:
        teacher = store.teacher_by_key(hashlib.sha256(key.encode()).hexdigest())
        if teacher:
            return teacher
        raise HTTPException(401, "Invalid teacher credentials.")
    if request.headers.get("X-Medlearn-Token"):
        raise HTTPException(401, "Teacher credentials required.")
    if os.getenv("MEDLEARN_PUBLIC_DEMO", "0") == "1":
        # Opt-in hosted demo: the keyless teacher workspace is open to anyone with the URL.
        return store.local_teacher()
    host = request.headers.get("host", "")
    match = re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?", host, re.IGNORECASE)
    origin = request.headers.get("origin")
    if (not request.client or request.client.host not in {"127.0.0.1", "::1"} or not match
        or (match.group(1) and not 1 <= int(match.group(1)) <= 65535)
        or (origin and origin.lower() != f"{request.url.scheme}://{host}".lower())):
        raise HTTPException(403, "Teacher workspace is available locally only.")
    return store.local_teacher()


class PatientInput(BaseModel):
    name: Name
    age: int = Field(ge=1, le=120, strict=True)
    presentation: Literal["female", "male"]
    personality: Literal["anxious", "reserved", "friendly", "skeptical"]
    symptoms: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


@router.get("/workspace")
def workspace(teacher: dict = Depends(current_teacher)) -> dict:
    return {"name": teacher["name"], "class_code": teacher["class_code"],
            "students": store.teacher_roster(teacher["id"]), "patients": store.teacher_patients(teacher["id"])}


@router.post("/patients", status_code=201)
def publish(body: PatientInput, teacher: dict = Depends(current_teacher)) -> dict:
    return {"id": store.publish_patient(teacher["id"], **body.model_dump())}


@router.get("/students/{student_id}/progress")
def student_progress(student_id: str, teacher: dict = Depends(current_teacher)) -> dict:
    import json

    progress = store.teacher_student_progress(teacher["id"], student_id)
    if progress is None:
        raise HTTPException(404, "This student is not enrolled in your class.")
    sessions = []
    for session in progress["sessions"]:
        report = json.loads(session.pop("report") or "{}")
        grading = report.get("grading") or {}
        sessions.append({
            **session, "assessment_status": report.get("status"),
            "percentage": grading.get("percentage"),
            "grading_status": grading.get("status"),
            "strengths": report.get("strengths", []), "actions": report.get("actions", []),
            "criteria": [{"id": key, "score": value.get("score"), "status": value.get("status"),
                          "rationale": value.get("rationale")}
                         for key, value in report.get("criteria", {}).items()],
        })
    return {**progress, "sessions": sessions}
