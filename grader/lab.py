"""Loopback-only transcript testing and inspection of exact model inputs."""

import json
import os
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

import llm
from db import store
from grader.assessment import ASSESSMENT_POLICY, assess, fingerprint
from grader.conversation import PROFILES, prepare
from grader.scoring import summarize


def local_only(request: Request):
    if request.client is None or request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "The assessment lab is available on the local machine only.")


router = APIRouter(prefix="/assessment-lab", tags=["Assessment developer lab"], dependencies=[Depends(local_only)])


class PreviewInput(BaseModel):
    """Internal test harness input, independent of the provisional patient-session API."""

    snapshot: dict
    profile: Literal["general", "chest_discomfort", "suspected_heart_attack"]


class RunInput(BaseModel):
    confirm: Literal[True]
    runs: Literal[1]
    preview_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def historical_output_limit(run_id: str, report: dict) -> dict | None:
    """Recognize the old gateway's lossy error using recorded token usage, without rewriting it."""
    failure = report.get("validation_failure") or {}
    if report.get("reason_codes") != ["unsupported_assessment"] or failure.get("issues") != [
        {"type": "ValueError", "message": "Incomplete model response"},
    ]:
        return None
    stages = ["integrity", "grading", "review"]
    if failure.get("stage") not in stages:
        return None
    index = stages.index(failure["stage"])
    trace = store.get_assessment_trace(run_id)
    usage = store.assessment_call_usage(run_id)
    if (len(trace) != index + 1 or len(usage) != index + 1
        or trace[index]["stage"] != failure["stage"] or trace[index]["output"] != {"error_type": "ValueError"}
        or usage[index]["purpose"] != ["checker", "grader", "checker"][index]
        or usage[index]["output_tokens"] != 4000):
        return None
    return {"stage": failure["stage"], "type": "HistoricalOutputLimit", "finish_reason": "length",
            "max_tokens": 4000, "output_tokens": 4000, "inferred_from_recorded_usage": True}


def retry_prefix(run_id: str) -> tuple[dict, list[dict], str] | None:
    """Reuse an exact prefix for transport failures or the obsolete parallel review format."""
    source = store.get_lab_run(run_id)
    if source is None or not source["report"]:
        return None
    if source["snapshot"].get("policy_sha256") != fingerprint(ASSESSMENT_POLICY):
        return None
    validation = source["report"].get("validation_failure") or {}
    if validation == {"stage": "review", "issues": [{"type": "ValueError",
            "message": "Review corrections must match the criteria marked correct"}]}:
        trace = store.get_assessment_trace(run_id)
        if (len(trace) == 3 and [item["stage"] for item in trace] == ["integrity", "grading", "review"]
                and all(item.get("messages") and "error_type" not in item["output"] for item in trace)):
            archived = json.loads(trace[2]["messages"][1]["content"]).get("output_schema", {}).get("properties", {})
            if {"criterion_reviews", "corrections"} <= archived.keys():
                # That exact schema has been replaced by linked decisions. The
                # assessor rechecks BOTH cached requests before any new call.
                # A semantic review rejection never enters this recovery path.
                return source["snapshot"], trace[:2], "review"
        return None
    failure = source["report"].get("provider_failure") or historical_output_limit(run_id, source["report"]) or {}
    if not (failure.get("type") in {"APITimeoutError", "APIConnectionError"}
            or failure.get("type") in {"IncompleteResponseError", "HistoricalOutputLimit"}
            and failure.get("finish_reason") == "length"):
        return None
    stages = ["integrity", "grading", "review"]
    failed = failure.get("stage")
    if failed not in stages:
        return None
    trace = store.get_assessment_trace(run_id)
    index = stages.index(failed)
    if len(trace) != index + 1 or trace[index]["stage"] != failed or "error_type" not in trace[index]["output"]:
        return None
    prefix = trace[:index]
    if any(item["stage"] != stages[i] or not item.get("messages") or "error_type" in item["output"]
           for i, item in enumerate(prefix)):
        return None
    return source["snapshot"], prefix, failed


def view(run_id: str) -> dict:
    run = store.get_lab_run(run_id)
    if run is None:
        raise HTTPException(404, "Unknown assessment preview")
    recovery = None
    if run["report"] is None and run["snapshot"].get("resume_plan"):
        recovery = {**run["snapshot"]["resume_plan"], "prepared": True}
    elif plan := retry_prefix(run_id):
        _, prefix, failed = plan
        recovery = {"source_run_id": run_id, "from_stage": failed,
                    "reused_stages": [item["stage"] for item in prefix],
                    "model_calls_remaining": 3 - len(prefix), "prepared": False}
    return {
        "run_id": run_id,
        "prepared": run["snapshot"],
        "report": run["report"],
        "preview_sha256": fingerprint(run["snapshot"]),
        "trace": store.get_assessment_trace(run_id),
        "grading": summarize(run["snapshot"], run["report"]),
        "recovery": recovery,
        "failure_diagnostics": historical_output_limit(run_id, run["report"]) if run["report"] else None,
        "requires_preview": run["snapshot"].get("policy_sha256") != fingerprint(ASSESSMENT_POLICY),
    }


@router.get("/config")
def config() -> dict:
    provider, model = llm.text_model()
    mock = os.getenv("MOCK") == "1"
    key_name = "OPENROUTER_API_KEY" if provider == "openrouter" else "OPENAI_API_KEY"
    return {
        "profiles": list(PROFILES),
        "provider": provider,
        "model": model,
        "mock": mock,
        "ready": mock or bool(os.getenv(key_name)),
        "required_key": key_name,
        "reason": None
        if mock or os.getenv(key_name)
        else f"Add {key_name} to the project .env file, then reload settings.",
    }


@router.post("/reload-config")
def reload_config() -> dict:
    llm.reload_text_configuration()
    return config()


@router.get("/example")
def example() -> dict:
    path = Path(__file__).resolve().parents[1] / "fixtures" / "david_miller_interview.json"
    if not path.exists():
        raise HTTPException(404, "David's transcript file is unavailable. Upload your own JSON.")
    return json.loads(path.read_text(encoding="utf-8"))


@router.post("/preview")
def preview(body: PreviewInput) -> dict:
    if len(json.dumps(body.snapshot).encode()) > 250_000:
        raise HTTPException(413, "The transcript JSON exceeds the lab's 250 KB input limit.")
    turns = body.snapshot.get("turns")
    if not isinstance(turns, list) or not turns:
        raise HTTPException(422, "Supply a nonempty turns array in the transcript JSON.")
    seen = set()
    for turn in turns:
        if (
            not isinstance(turn, dict)
            or type(turn.get("id")) is not int
            or turn["id"] in seen
            or turn.get("role") not in ("student", "patient")
            or (turn.get("idx") is not None and type(turn.get("idx")) is not int)
            or not isinstance(turn.get("text"), str)
            or not turn["text"].strip()
        ):
            raise HTTPException(422, "Each turn needs a unique integer id, integer or null idx, student/patient role and text.")
        seen.add(turn["id"])
    run_id = "lab-" + uuid.uuid4().hex
    snapshot = {**body.snapshot, "source_session_id": body.snapshot.get("session_id"), "session_id": run_id}
    try:
        prepared = prepare({**snapshot, "transcript_policy": "as_recorded"}, body.profile)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    store.create_lab_run(run_id, prepared)
    return view(run_id)


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    return view(run_id)


@router.post("/runs/{run_id}/retry-preview")
def retry_preview(run_id: str, body: RunInput) -> dict:
    current = view(run_id)
    if body.preview_sha256 != current["preview_sha256"]:
        raise HTTPException(409, "The input differs from the saved failed run.")
    plan = retry_prefix(run_id)
    if plan is None:
        raise HTTPException(409, "This saved failure has no safe reusable assessment prefix.")
    snapshot, prefix, failed = plan
    child_id = "lab-" + uuid.uuid4().hex
    child = {
        **snapshot, "session_id": child_id, "resume_source_run_id": run_id,
        "resume_cache_sha256": fingerprint(prefix),
        "resume_plan": {"source_run_id": run_id, "from_stage": failed,
                        "reused_stages": [item["stage"] for item in prefix], "model_calls_remaining": 3 - len(prefix)},
    }
    store.create_lab_run(child_id, child)
    for item in prefix:
        store.log_assessment_stage(child_id, item["stage"], item["output"], messages=item["messages"])
    return view(child_id)


@router.post("/runs/{run_id}")
def run(run_id: str, body: RunInput) -> dict:
    current = view(run_id)
    if body.preview_sha256 != current["preview_sha256"]:
        raise HTTPException(409, "The assessment input differs from the preview. Preview it again.")
    if current["report"] is not None:
        return current
    token = store.claim_assessment(run_id)
    if token is None:
        raise HTTPException(409, "This assessment is already running. Open its result after completion.")
    try:
        current = view(run_id)
        if current["report"] is None:
            snapshot = current["prepared"]
            if source_id := snapshot.get("resume_source_run_id"):
                plan = retry_prefix(source_id)
                if plan is None or fingerprint(plan[1]) != snapshot["resume_cache_sha256"]:
                    raise HTTPException(409, "The saved stages changed. No provider request was made.")
                report = assess(snapshot, cached_stages=plan[1])
                report["resumed_from_run"] = source_id
            else:
                report = assess(snapshot)
            store.save_lab_report(run_id, report)
        return view(run_id)
    finally:
        store.release_assessment(run_id, token)
