"""All database access. Owner: P3. Everyone else calls these functions; nobody writes SQL elsewhere."""
import json
import os
import sqlite3
import threading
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


# Columns added after the first schema version. Existing databases get them via ALTER TABLE (data kept).
_MIGRATIONS = {"llm_calls": {"cost_usd": "REAL"}}


def init_db() -> None:
    with _lock:
        _db().executescript(_SCHEMA.read_text(encoding="utf-8"))
        for table, cols in _MIGRATIONS.items():
            have = {r["name"] for r in _db().execute(f"PRAGMA table_info({table})").fetchall()}
            for col, typ in cols.items():
                if col not in have:
                    _db().execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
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
    _exec("INSERT INTO sessions (id, student_id, case_id, persona_id, mode) VALUES (?,?,?,?,?)",
          (session_id, student_id, case_id, persona_id, mode))


def end_session(session_id: str) -> None:
    _exec("UPDATE sessions SET ended_at = datetime('now') WHERE id = ?", (session_id,))


# --- logging (called by engine, voice, eval) ----------------------------------
def log_turn(session_id: str, idx: int, role: str, text: str) -> None:
    _exec("INSERT INTO turns (session_id, idx, role, text) VALUES (?,?,?,?)", (session_id, idx, role, text))


def log_unlock(session_id: str, turn_idx: int, topic: str, fact_id: str | None, stage: str) -> None:
    _exec("INSERT INTO unlocks (session_id, turn_idx, topic, fact_id, stage) VALUES (?,?,?,?,?)",
          (session_id, turn_idx, topic, fact_id, stage))


def log_trust(session_id: str, turn_idx: int, value: float, delta: float, reason: str) -> None:
    _exec("INSERT INTO trust_events (session_id, turn_idx, value, delta, reason) VALUES (?,?,?,?,?)",
          (session_id, turn_idx, value, delta, reason))


def log_flag(session_id: str, turn_idx: int, type_: str, detail: str) -> None:
    _exec("INSERT INTO flags (session_id, turn_idx, type, detail) VALUES (?,?,?,?)",
          (session_id, turn_idx, type_, detail))


def log_latency(session_id: str, turn_idx: int, ms: float, path: str) -> None:
    _exec("INSERT INTO latency (session_id, turn_idx, ms, path) VALUES (?,?,?,?)",
          (session_id, turn_idx, ms, path))


def log_llm_call(session_id: str | None, purpose: str, provider: str, model: str,
                 input_tokens: int, output_tokens: int, ms: float, cost_usd: float | None = None) -> None:
    _exec("INSERT INTO llm_calls (session_id, purpose, provider, model, input_tokens, output_tokens, ms, cost_usd) "
          "VALUES (?,?,?,?,?,?,?,?)",
          (session_id, purpose, provider, model, input_tokens, output_tokens, ms, cost_usd))


def save_report(session_id: str, report: dict) -> None:
    _exec("INSERT OR REPLACE INTO reports (session_id, json) VALUES (?,?)", (session_id, json.dumps(report)))


# --- reads (grader, eval, progress) -------------------------------------------
def get_turns(session_id: str) -> list[dict]:
    return _query("SELECT * FROM turns WHERE session_id = ? "
                  "ORDER BY idx, CASE role WHEN 'student' THEN 0 ELSE 1 END, id", (session_id,))


def get_unlocks(session_id: str) -> list[dict]:
    return _query("SELECT * FROM unlocks WHERE session_id = ? ORDER BY id", (session_id,))


def get_trust_events(session_id: str) -> list[dict]:
    return _query("SELECT * FROM trust_events WHERE session_id = ? ORDER BY id", (session_id,))


def get_report(session_id: str) -> dict | None:
    rows = _query("SELECT json FROM reports WHERE session_id = ?", (session_id,))
    return json.loads(rows[0]["json"]) if rows else None


def get_student_reports(student_id: str) -> list[dict]:
    rows = _query("SELECT r.json FROM reports r JOIN sessions s ON s.id = r.session_id "
                  "WHERE s.student_id = ? ORDER BY r.t", (student_id,))
    return [json.loads(r["json"]) for r in rows]


def save_eval_run(run_id: str, prompt_version: str, config: dict, results: dict) -> None:
    _exec("INSERT INTO eval_runs (id, prompt_version, config_json, results_json) VALUES (?,?,?,?)",
          (run_id, prompt_version, json.dumps(config), json.dumps(results)))


def get_flags(session_id: str) -> list[dict]:
    return _query("SELECT * FROM flags WHERE session_id = ? ORDER BY id", (session_id,))


def usage_summary() -> list[dict]:
    """Token use per provider/model/purpose: check this to watch the key budget."""
    return _query("SELECT provider, model, purpose, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens, "
                  "SUM(output_tokens) AS output_tokens, SUM(cost_usd) AS cost_usd FROM llm_calls "
                  "GROUP BY provider, model, purpose")
