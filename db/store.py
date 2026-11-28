"""All database access. Owner: P3. Everyone else calls these functions; nobody writes SQL elsewhere."""

import json
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

_SCHEMA = Path(__file__).with_name("schema.sql")
_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(os.getenv("DB_PATH", "bedside.sqlite"), check_same_thread=False)
        _conn.row_factory = sqlite3.Row
    return _conn


def init_db() -> None:
    with _lock:
        _db().executescript(_SCHEMA.read_text(encoding="utf-8"))
        columns = {row["name"] for row in _db().execute("PRAGMA table_info(assessment_stages)")}
        if "request_json" not in columns:
            _db().execute("ALTER TABLE assessment_stages ADD COLUMN request_json TEXT")
        _db().commit()


def _exec(sql: str, args: tuple = ()) -> None:
    with _lock:
        _db().execute(sql, args)
        _db().commit()


def _query(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    with _lock:
        return [dict(r) for r in _db().execute(sql, args).fetchall()]


# --- sessions -----------------------------------------------------------------
def start_session(session_id: str, student_id: str, case_id: str, persona_id: str, mode: str) -> None:
    _exec("INSERT OR IGNORE INTO students (id) VALUES (?)", (student_id,))
    _exec(
        "INSERT INTO sessions (id, student_id, case_id, persona_id, mode) VALUES (?,?,?,?,?)",
        (session_id, student_id, case_id, persona_id, mode),
    )


def end_session(session_id: str) -> None:
    _exec("UPDATE sessions SET ended_at = datetime('now') WHERE id = ?", (session_id,))


# --- logging (called by engine, voice, eval) ----------------------------------
def log_turn(session_id: str, idx: int, role: str, text: str) -> None:
    _exec("INSERT INTO turns (session_id, idx, role, text) VALUES (?,?,?,?)", (session_id, idx, role, text))


def log_unlock(session_id: str, turn_idx: int, topic: str, fact_id: str | None, stage: str) -> None:
    _exec(
        "INSERT INTO unlocks (session_id, turn_idx, topic, fact_id, stage) VALUES (?,?,?,?,?)",
        (session_id, turn_idx, topic, fact_id, stage),
    )


def log_trust(session_id: str, turn_idx: int, value: float, delta: float, reason: str) -> None:
    _exec(
        "INSERT INTO trust_events (session_id, turn_idx, value, delta, reason) VALUES (?,?,?,?,?)",
        (session_id, turn_idx, value, delta, reason),
    )


def log_flag(session_id: str, turn_idx: int, type_: str, detail: str) -> None:
    _exec(
        "INSERT INTO flags (session_id, turn_idx, type, detail) VALUES (?,?,?,?)", (session_id, turn_idx, type_, detail)
    )


def log_latency(session_id: str, turn_idx: int, ms: float, path: str) -> None:
    _exec("INSERT INTO latency (session_id, turn_idx, ms, path) VALUES (?,?,?,?)", (session_id, turn_idx, ms, path))


def log_llm_call(
    session_id: str | None, purpose: str, provider: str, model: str, input_tokens: int | None, output_tokens: int | None, ms: float
) -> None:
    _exec(
        "INSERT INTO llm_calls (session_id, purpose, provider, model, input_tokens, output_tokens, ms) "
        "VALUES (?,?,?,?,?,?,?)",
        (session_id, purpose, provider, model, input_tokens, output_tokens, ms),
    )


def save_report(session_id: str, report: dict) -> None:
    _exec("INSERT OR REPLACE INTO reports (session_id, json) VALUES (?,?)", (session_id, json.dumps(report)))


# --- reads (grader, eval, progress) -------------------------------------------
def get_turns(session_id: str) -> list[dict]:
    return _query(
        "SELECT * FROM turns WHERE session_id = ? ORDER BY idx, CASE role WHEN 'student' THEN 0 ELSE 1 END, id",
        (session_id,),
    )


def get_unlocks(session_id: str) -> list[dict]:
    return _query("SELECT * FROM unlocks WHERE session_id = ? ORDER BY id", (session_id,))


def get_trust_events(session_id: str) -> list[dict]:
    return _query("SELECT * FROM trust_events WHERE session_id = ? ORDER BY id", (session_id,))


def get_report(session_id: str) -> dict | None:
    rows = _query("SELECT json FROM reports WHERE session_id = ?", (session_id,))
    return json.loads(rows[0]["json"]) if rows else None


def get_student_reports(student_id: str) -> list[dict]:
    rows = _query(
        "SELECT r.json FROM reports r JOIN sessions s ON s.id = r.session_id WHERE s.student_id = ? ORDER BY r.t",
        (student_id,),
    )
    return [json.loads(r["json"]) for r in rows]


def usage_summary() -> list[dict]:
    """Token use per provider/model/purpose: check this to watch the key budget."""
    return _query(
        "SELECT provider, model, purpose, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens, "
        "SUM(output_tokens) AS output_tokens, "
        "SUM(CASE WHEN input_tokens IS NULL OR output_tokens IS NULL THEN 1 ELSE 0 END) AS calls_without_usage "
        "FROM llm_calls GROUP BY provider, model, purpose"
    )


def assessment_call_usage(session_id: str) -> list[dict]:
    """Read recorded token usage and timings without another provider call."""
    return _query(
        "SELECT purpose,provider,model,input_tokens,output_tokens,ms FROM llm_calls "
        "WHERE session_id = ? ORDER BY id", (session_id,),
    )


def freeze_assessment(session_id: str, context: dict) -> dict:
    """Close the session and capture the first assessment input in one transaction."""
    with _lock, _db() as conn:
        conn.execute("UPDATE sessions SET ended_at = COALESCE(ended_at, datetime('now')) WHERE id = ?", (session_id,))
        previous = conn.execute("SELECT snapshot FROM assessment_inputs WHERE session_id = ?", (session_id,)).fetchone()
        if previous:
            return json.loads(previous["snapshot"])
        rows = conn.execute(
            "SELECT id, idx, role, text, t FROM turns WHERE session_id = ? "
            "ORDER BY idx, CASE role WHEN 'student' THEN 0 ELSE 1 END, id",
            (session_id,),
        )
        snapshot = {**context, "session_id": session_id, "turns": [dict(row) for row in rows]}
        conn.execute("INSERT INTO assessment_inputs VALUES (?,?)", (session_id, json.dumps(snapshot)))
        return snapshot


def publish_assessment(session_id: str, report: dict) -> dict:
    with _lock, _db() as conn:
        conn.execute("INSERT OR IGNORE INTO reports(session_id,json) VALUES (?,?)", (session_id, json.dumps(report)))
        row = conn.execute("SELECT json FROM reports WHERE session_id = ?", (session_id,)).fetchone()
        return json.loads(row["json"])


def log_assessment_stage(session_id: str, stage: str, output: dict, *, messages: list[dict] | None = None) -> None:
    """Restricted audit record, governed by the same retention policy as transcripts."""
    _exec(
        "INSERT INTO assessment_stages(session_id,stage,output_json,request_json) VALUES (?,?,?,?)",
        (session_id, stage, json.dumps(output), json.dumps(messages) if messages is not None else None),
    )


def get_assessment_trace(session_id: str) -> list[dict]:
    rows = _query(
        "SELECT stage,request_json,output_json FROM assessment_stages WHERE session_id=? ORDER BY id", (session_id,)
    )
    return [
        {
            "stage": row["stage"],
            "messages": json.loads(row["request_json"]) if row["request_json"] else None,
            "output": json.loads(row["output_json"]),
        }
        for row in rows
    ]


def create_lab_run(run_id: str, snapshot: dict) -> None:
    _exec("INSERT INTO assessment_lab_runs(id,input_json) VALUES (?,?)", (run_id, json.dumps(snapshot)))


def get_lab_run(run_id: str) -> dict | None:
    rows = _query("SELECT input_json,report_json FROM assessment_lab_runs WHERE id=?", (run_id,))
    if not rows:
        return None
    return {
        "snapshot": json.loads(rows[0]["input_json"]),
        "report": json.loads(rows[0]["report_json"]) if rows[0]["report_json"] else None,
    }


def recent_lab_runs(limit: int = 20) -> list[dict]:
    """Bounded local diagnostics; preserve stored input and report artifacts."""
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Diagnostic run limit must be between 1 and 50")
    return [
        {"id": row["id"], "snapshot": json.loads(row["input_json"]),
         "report": json.loads(row["report_json"]) if row["report_json"] else None}
        for row in _query(
            "SELECT id,input_json,report_json FROM assessment_lab_runs ORDER BY rowid DESC LIMIT ?", (limit,)
        )
    ]


def save_lab_report(run_id: str, report: dict) -> None:
    _exec("UPDATE assessment_lab_runs SET report_json=? WHERE id=?", (json.dumps(report), run_id))


def claim_assessment(session_id: str) -> str | None:
    """Bound each session to one worker for longer than the three provider timeouts."""
    token = uuid.uuid4().hex
    now = time.time()
    with _lock, _db() as conn:
        conn.execute("DELETE FROM assessment_leases WHERE session_id = ? AND expires_at < ?", (session_id, now))
        cursor = conn.execute("INSERT OR IGNORE INTO assessment_leases VALUES (?,?,?)", (session_id, token, now + 1050))
        return token if cursor.rowcount else None


def release_assessment(session_id: str, token: str) -> None:
    _exec("DELETE FROM assessment_leases WHERE session_id = ? AND token = ?", (session_id, token))


def active_assessment_ids() -> list[str]:
    return [row["session_id"] for row in _query(
        "SELECT session_id FROM assessment_leases WHERE expires_at > ?", (time.time(),)
    )]


def get_assessment_input(session_id: str) -> dict | None:
    rows = _query("SELECT snapshot FROM assessment_inputs WHERE session_id = ?", (session_id,))
    return json.loads(rows[0]["snapshot"]) if rows else None


def get_session_record(session_id: str) -> dict | None:
    rows = _query("SELECT * FROM sessions WHERE id = ?", (session_id,))
    return rows[0] if rows else None


def save_reflection(session_id: str, reflection: dict[str, str]) -> None:
    _exec(
        "INSERT INTO coaching_reflections(session_id,reflection_json) VALUES (?,?) "
        "ON CONFLICT(session_id) DO UPDATE SET reflection_json=excluded.reflection_json, updated_at=datetime('now')",
        (session_id, json.dumps(reflection)),
    )


def get_reflection(session_id: str) -> dict | None:
    rows = _query("SELECT reflection_json FROM coaching_reflections WHERE session_id = ?", (session_id,))
    return json.loads(rows[0]["reflection_json"]) if rows else None
