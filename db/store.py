"""All database access. Owner: P3. Everyone else calls these functions; nobody writes SQL elsewhere."""

import json
import os
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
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
        columns = {row["name"] for row in _db().execute("PRAGMA table_info(assessment_stages)")}
        if "request_json" not in columns:
            _db().execute("ALTER TABLE assessment_stages ADD COLUMN request_json TEXT")
        # Existing databases are upgraded in place; legacy values remain unknown.
        additions = {
            "sessions": {"patient_name": "TEXT", "patient_age": "INTEGER", "persona_label": "TEXT",
                         "assessment_stale": "INTEGER NOT NULL DEFAULT 0", "comfort_start": "INTEGER",
                         "patient_left": "INTEGER NOT NULL DEFAULT 0"},
            "turns": {"occurred_at": "TEXT", "recorded_at": "TEXT", "source": "TEXT",
                      "delivery_status": "TEXT", "association_status": "TEXT", "event_id": "TEXT"},
        }
        for table, columns in additions.items():
            present = {row["name"] for row in _db().execute(f"PRAGMA table_info({table})")}
            for name, kind in columns.items():
                if name not in present:
                    _db().execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
        _db().execute("CREATE UNIQUE INDEX IF NOT EXISTS turns_session_event ON turns(session_id, event_id)")
        for table, cols in _MIGRATIONS.items():
            have = {r["name"] for r in _db().execute(f"PRAGMA table_info({table})").fetchall()}
            for col, typ in cols.items():
                if col not in have:
                    _db().execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        _db().commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")  # noqa: UP017 - Windows also runs Python 3.10.


def _exec(sql: str, args: tuple = ()) -> None:
    with _lock:
        _db().execute(sql, args)
        _db().commit()


def _query(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    with _lock:
        return [dict(r) for r in _db().execute(sql, args).fetchall()]


# --- sessions -----------------------------------------------------------------
def start_session(session_id: str, student_id: str, case_id: str, persona_id: str, mode: str,
                  patient_name: str | None = None, patient_age: int | None = None,
                  persona_label: str | None = None, *, comfort_start: int | None = None) -> None:
    _exec("INSERT OR IGNORE INTO students (id) VALUES (?)", (student_id,))
    _exec("INSERT INTO sessions (id, student_id, case_id, persona_id, mode, started_at, patient_name, patient_age, persona_label, comfort_start) VALUES (?,?,?,?,?,?,?,?,?,?)",
          (session_id, student_id, case_id, persona_id, mode, _now(), patient_name, patient_age, persona_label, comfort_start))


def end_session(session_id: str) -> None:
    _exec("UPDATE sessions SET ended_at = COALESCE(ended_at, ?) WHERE id = ?", (_now(), session_id))


# --- logging (called by engine, voice, eval) ----------------------------------
def log_turn(session_id: str, idx: int | None, role: str, text: str, *, occurred_at: str | None = None,
             source: str | None = None, delivery_status: str | None = None,
             association_status: str | None = None, event_id: str | None = None,
             recovered: bool = False, patient_left: bool = False) -> int:
    with _lock:
        changed = False
        previous = _db().execute("SELECT * FROM turns WHERE session_id = ? AND event_id = ?", (session_id, event_id)).fetchone() if event_id else None
        if previous:
            if previous["role"] != role:
                raise ValueError("event_id already belongs to a different speaker")
            if previous["delivery_status"] == "unverified" and delivery_status in {"unverified", "final", "generated_unverified", "interrupted"} and text.startswith(previous["text"]):
                if previous["idx"] is not None and idx is not None and previous["idx"] != idx:
                    raise ValueError("event_id already belongs to a different turn")
                if previous["idx"] is not None and idx is None:
                    idx = previous["idx"]
                    association_status = previous["association_status"]
                changed = (previous["text"], previous["idx"], previous["delivery_status"], previous["association_status"]) != (text, idx, delivery_status, association_status)
                if changed:
                    _db().execute("UPDATE turns SET idx = ?, text = ?, occurred_at = ?, recorded_at = ?, source = ?, delivery_status = ?, association_status = ? WHERE id = ?",
                                  (idx, text, occurred_at, _now(), source, delivery_status, association_status, previous["id"]))
            elif delivery_status == "unverified" and previous["text"].startswith(text):
                pass  # A delayed older draft must never replace the longer version.
            elif previous["text"] != text:
                raise ValueError("event_id already belongs to a different transcript")
            # An identical retry or a stale shorter draft must not replace a finalized record.
        else:
            changed = True
            inserted = _db().execute("INSERT INTO turns (session_id, idx, role, text, occurred_at, recorded_at, source, delivery_status, association_status, event_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                     (session_id, idx, role, text, occurred_at, _now(), source, delivery_status, association_status, event_id))
        if recovered and changed:
            _db().execute("UPDATE sessions SET assessment_stale = 1 WHERE id = ? AND EXISTS "
                          "(SELECT 1 FROM assessment_inputs WHERE session_id = ?)", (session_id, session_id))
        if patient_left:
            _db().execute("UPDATE sessions SET patient_left = 1 WHERE id = ?", (session_id,))
        _db().commit()
        return previous["id"] if previous else inserted.lastrowid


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
    session_id: str | None, purpose: str, provider: str, model: str, input_tokens: int | None,
    output_tokens: int | None, ms: float, cost_usd: float | None = None,
) -> None:
    # main: usage may be NULL (interrupted stream); P3: optional cost estimate
    _exec(
        "INSERT INTO llm_calls (session_id, purpose, provider, model, input_tokens, output_tokens, ms, cost_usd) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (session_id, purpose, provider, model, input_tokens, output_tokens, ms, cost_usd),
    )


def save_report(session_id: str, report: dict) -> None:
    _exec("INSERT OR REPLACE INTO reports (session_id, json) VALUES (?,?)", (session_id, json.dumps(report)))


def update_voice_cleanup(session_id: str, status: str) -> None:
    """Update cleanup without replacing the frozen assessment with a filtered view."""
    with _lock:
        conn = _db()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT json FROM reports WHERE session_id = ?", (session_id,)).fetchone()
            if row:
                report = json.loads(row["json"])
                report["voice_cleanup"] = status
                conn.execute("UPDATE reports SET json = ? WHERE session_id = ?", (json.dumps(report), session_id))
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def mark_report_incomplete(session_id: str) -> dict | None:
    """Atomically withhold assessment scores without overwriting concurrent cleanup updates."""
    with _lock:
        conn = _db()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT json FROM reports WHERE session_id = ?", (session_id,)).fetchone()
            if row:
                report = json.loads(row["json"])
                if report.get("transcript_complete") is not False:
                    report["transcript_complete"] = False
                    report["status"] = "unable_to_assess"
                    report["reason_codes"] = list(dict.fromkeys([*(report.get("reason_codes") or []), "incomplete_transcript"]))
                    for rating in report.get("criteria", {}).values():
                        rating.update(status="unable_to_assess", score=None, rationale="Transcript reported incomplete after assessment.",
                                      question_turn_id=None, evidence=[])
                    report.update(strengths=[], actions=[], diagnosis_claims=[], feedback="Transcript is incomplete; assessment is unavailable.")
                    conn.execute("UPDATE reports SET json = ? WHERE session_id = ?", (json.dumps(report), session_id))
            joined = conn.execute("SELECT r.json, s.assessment_stale, a.snapshot FROM reports r JOIN sessions s ON s.id = r.session_id LEFT JOIN assessment_inputs a ON a.session_id = r.session_id WHERE r.session_id = ?", (session_id,)).fetchone()
            conn.commit()
            return _report_view(dict(joined)) if joined else None
        except Exception:
            conn.rollback()
            raise


# --- reads (grader, eval, progress) -------------------------------------------
def get_turns(session_id: str) -> list[dict]:
    return _query("SELECT * FROM turns WHERE session_id = ? "
                  "ORDER BY CASE WHEN idx IS NULL THEN 1 ELSE 0 END, idx, CASE role WHEN 'student' THEN 0 ELSE 1 END, id", (session_id,))


def get_turn_by_event_id(session_id: str, event_id: str) -> dict | None:
    rows = _query("SELECT * FROM turns WHERE session_id = ? AND event_id = ?", (session_id, event_id))
    return rows[0] if rows else None


def get_conversation_turns(session_id: str) -> list[dict]:
    # Matched turns retain question/answer order even when transcripts arrive late.
    # Unmatched fragments are placed approximately by transcript-event receipt time.
    rows = get_turns(session_id)
    def timestamp(row: dict) -> str:
        return row["occurred_at"] or row["recorded_at"] or (row["t"].replace(" ", "T") + "Z")
    groups: list[list[dict]] = []
    unmatched = []
    for row in rows:
        if row["idx"] is None or row["association_status"] == "unmatched":
            unmatched.append(row)
        elif groups and groups[-1][0]["idx"] == row["idx"]:
            groups[-1].append(row)
        else:
            groups.append([row])
    anchors = [min(timestamp(row) for row in group) for group in groups]
    buckets: list[list[dict]] = [[] for _ in range(len(groups) + 1)]
    for row in sorted(unmatched, key=lambda item: (timestamp(item), item["id"])):
        position = next((i for i, anchor in enumerate(anchors) if timestamp(row) < anchor), len(groups))
        buckets[position].append(row)
    result = []
    for index, group in enumerate(groups):
        result.extend(buckets[index])
        result.extend(group)
    result.extend(buckets[-1])
    return result


def get_student_sessions(student_id: str) -> list[dict]:
    return _query("SELECT id, case_id, persona_id, persona_label, patient_name, started_at, ended_at FROM sessions WHERE student_id = ? ORDER BY started_at DESC", (student_id,))


def get_unlocks(session_id: str) -> list[dict]:
    return _query("SELECT * FROM unlocks WHERE session_id = ? ORDER BY id", (session_id,))


def get_trust_events(session_id: str) -> list[dict]:
    return _query("SELECT * FROM trust_events WHERE session_id = ? ORDER BY id", (session_id,))


def log_comfort(session_id: str, turn_id: int, before: int, after: int, reaction: str) -> None:
    _exec("INSERT INTO comfort_events (session_id, student_turn_id, before, after, reaction) VALUES (?,?,?,?,?)",
          (session_id, turn_id, before, after, reaction))


def comfort_for_turn(session_id: str, turn_id: int) -> dict | None:
    rows = _query("SELECT after FROM comfort_events WHERE session_id = ? AND student_turn_id = ?", (session_id, turn_id))
    return rows[0] if rows else None


def get_comfort_history(session_id: str, start: int | None) -> dict | None:
    if start is None:
        return None
    rows = _query("SELECT student_turn_id AS turn_id, before, after, reaction FROM comfort_events "
                  "WHERE session_id = ? ORDER BY rowid", (session_id,))
    end = rows[-1]["after"] if rows else start
    record = get_session_record(session_id)
    return {"start": start, "end": end, "patient_left": bool(record and record["patient_left"]),
            "changes": [row for row in rows if row["before"] != row["after"]],
            "unrated_turns": sum(row["reaction"] == "rating_unavailable" for row in rows)}


def assessment_turns_unreliable(turns: list[dict], *, transcript_only: bool = False) -> bool:
    return any(
        turn.get("association_status") != "matched"
        or turn.get("delivery_status") not in (
            {"final", "generated_unverified"} if transcript_only and turn.get("role") == "patient" else {"final"}
        )
        or turn.get("source") not in {"typed", "voice"}
        for turn in turns
    )


def _report_view(row: dict) -> dict:
    report = json.loads(row["json"])
    snapshot_raw = row.get("snapshot")
    try:
        snapshot = json.loads(snapshot_raw) if snapshot_raw else None
        turns = snapshot.get("turns") if isinstance(snapshot, dict) else None
        as_recorded = isinstance(snapshot, dict) and (snapshot.get("release") or {}).get("transcript_policy") == "as_recorded"
        unreliable = (snapshot_raw is not None and (not isinstance(turns, list) or (
            not as_recorded and assessment_turns_unreliable(
                turns, transcript_only=snapshot.get("assessment_evidence") == "transcript",
            )
        )))
    except (TypeError, ValueError, AttributeError):
        unreliable = True
    if row.get("assessment_stale") or unreliable:
        reason = "transcript_changed_after_assessment" if row.get("assessment_stale") else "unreliable_transcription"
        report.update(status="unable_to_assess", strengths=[], actions=[], diagnosis_claims=[],
                      feedback="Transcript evidence is incomplete or unverified; assessment is unavailable.")
        if row.get("assessment_stale"):
            report["transcript_complete"] = False
        report["reason_codes"] = list(dict.fromkeys([*(report.get("reason_codes") or []), reason]))
        for rating in report.get("criteria", {}).values():
            rating.update(status="unable_to_assess", score=None, rationale="Transcript evidence is incomplete or unverified.",
                          question_turn_id=None, evidence=[])
    return report


def get_report(session_id: str) -> dict | None:
    rows = _query("SELECT r.json, s.assessment_stale, a.snapshot FROM reports r JOIN sessions s ON s.id = r.session_id LEFT JOIN assessment_inputs a ON a.session_id = r.session_id WHERE r.session_id = ?", (session_id,))
    return _report_view(rows[0]) if rows else None


def get_student_reports(student_id: str) -> list[dict]:
    rows = _query(
        "SELECT r.json, s.assessment_stale, a.snapshot FROM reports r JOIN sessions s ON s.id = r.session_id LEFT JOIN assessment_inputs a ON a.session_id = r.session_id WHERE s.student_id = ? ORDER BY r.t",
        (student_id,),
    )
    return [_report_view(r) for r in rows]


def save_eval_run(run_id: str, prompt_version: str, config: dict, results: dict) -> None:
    _exec("INSERT INTO eval_runs (id, prompt_version, config_json, results_json) VALUES (?,?,?,?)",
          (run_id, prompt_version, json.dumps(config), json.dumps(results)))


def get_flags(session_id: str) -> list[dict]:
    return _query("SELECT * FROM flags WHERE session_id = ? ORDER BY id", (session_id,))


def get_practice_attempts(student_id: str, *, limit: int) -> tuple[int, list[dict]]:
    rows = _query(
        """
        SELECT s.id, s.patient_name, s.mode, s.ended_at, s.assessment_stale, s.comfort_start, s.patient_left,
               COALESCE(s.ended_at, r.t, s.started_at) AS finished_at,
               (SELECT e.after FROM comfort_events e WHERE e.session_id = s.id ORDER BY e.rowid DESC LIMIT 1) AS comfort_end,
               a.snapshot, r.json, COALESCE(l.expires_at > ?, 0) AS processing,
               COUNT(*) OVER () AS total
        FROM sessions s
        LEFT JOIN assessment_inputs a ON a.session_id = s.id
        LEFT JOIN reports r ON r.session_id = s.id
        LEFT JOIN assessment_leases l ON l.session_id = s.id
        WHERE s.student_id = ? AND s.mode IN ('voice', 'text')
          AND (a.session_id IS NOT NULL OR r.session_id IS NOT NULL)
        ORDER BY finished_at DESC, s.started_at DESC, s.id DESC
        LIMIT ?
        """,
        (time.time(), student_id, limit),
    )
    total = rows[0]["total"] if rows else 0
    for row in rows:
        row["report"] = _report_view(row) if row["json"] is not None else None
        raw_snapshot = row["snapshot"]
        row["snapshot"] = json.loads(raw_snapshot) if raw_snapshot is not None else None
    return total, rows


def usage_summary() -> list[dict]:
    """Token use per provider/model/purpose: check this to watch the key budget."""
    return _query(
        "SELECT provider, model, purpose, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens, "
        "SUM(output_tokens) AS output_tokens, SUM(cost_usd) AS cost_usd, "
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
            "SELECT id, idx, role, text, t, source, delivery_status, association_status, occurred_at, recorded_at "
            "FROM turns WHERE session_id = ? "
            "ORDER BY idx, CASE role WHEN 'student' THEN 0 ELSE 1 END, id",
            (session_id,),
        )
        snapshot = {**context, "session_id": session_id, "turns": [dict(row) for row in rows]}
        conn.execute("INSERT INTO assessment_inputs VALUES (?,?)", (session_id, json.dumps(snapshot)))
        return snapshot


def publish_assessment(session_id: str, report: dict, *, replace_rejected_request: bool = False) -> dict:
    with _lock, _db() as conn:
        payload = json.dumps(report)
        conn.execute("INSERT OR IGNORE INTO reports(session_id,json) VALUES (?,?)", (session_id, payload))
        if replace_rejected_request:
            conn.execute(
                "UPDATE reports SET json = ? WHERE session_id = ? AND EXISTS "
                "(SELECT 1 FROM json_each(reports.json, '$.reason_codes') WHERE value = 'provider_request_rejected')",
                (payload, session_id),
            )
        row = conn.execute("SELECT r.json, s.assessment_stale, a.snapshot FROM reports r JOIN sessions s ON s.id = r.session_id LEFT JOIN assessment_inputs a ON a.session_id = r.session_id WHERE r.session_id = ?", (session_id,)).fetchone()
        return _report_view(dict(row))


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

def add_teacher(name: str, key_hash: str, class_code: str) -> None:
    _exec("INSERT INTO teachers VALUES (?, ?, ?, ?)", (uuid.uuid4().hex, name, key_hash, class_code))


def teacher_by_key(key_hash: str) -> dict | None:
    rows = _query("SELECT id, name, class_code FROM teachers WHERE key_hash = ?", (key_hash,))
    return rows[0] if rows else None


def enrollment(student_id: str) -> dict | None:
    rows = _query("SELECT t.name AS teacher, e.display_name FROM enrollments e "
                  "JOIN teachers t ON t.id=e.teacher_id WHERE student_id=?", (student_id,))
    return rows[0] if rows else None


def enroll(student_id: str, name: str, class_code: str) -> bool:
    with _lock, _db() as conn:
        teacher = conn.execute("SELECT id FROM teachers WHERE class_code=?", (class_code,)).fetchone()
        if not teacher:
            return False
        conn.execute(
            "INSERT INTO enrollments VALUES (?, ?, ?, ?) ON CONFLICT(student_id) DO UPDATE SET "
            "teacher_id=excluded.teacher_id, display_name=excluded.display_name, joined_at=CASE "
            "WHEN teacher_id=excluded.teacher_id THEN joined_at ELSE excluded.joined_at END",
            (student_id, teacher["id"], name, _now()))
        return True


def leave_class(student_id: str) -> None:
    _exec("DELETE FROM enrollments WHERE student_id=?", (student_id,))


def teacher_roster(teacher_id: str) -> list[dict]:
    return _query("SELECT e.student_id AS id, e.display_name, COUNT(s.id) AS sessions, COUNT(s.ended_at) AS completed, "
                  "MAX(s.started_at) AS last_practice FROM enrollments e LEFT JOIN sessions s ON "
                  "s.student_id=e.student_id AND s.started_at>=e.joined_at AND s.mode IN ('voice','text') "
                  "WHERE e.teacher_id=? GROUP BY e.student_id ORDER BY e.display_name COLLATE NOCASE, e.student_id",
                  (teacher_id,))


def publish_patient(teacher_id: str, name: str, age: int, presentation: str, personality: str, symptoms: str) -> str:
    patient_id = "custom_" + uuid.uuid4().hex
    _exec("INSERT INTO teacher_patients VALUES (?, ?, ?, ?, ?, ?, ?)",
          (patient_id, teacher_id, name, age, presentation, personality, symptoms))
    return patient_id


def teacher_patients(teacher_id: str) -> list[dict]:
    return _query("SELECT id, name, age, presentation, personality, symptoms FROM teacher_patients "
                  "WHERE teacher_id=? ORDER BY rowid DESC", (teacher_id,))


def class_patients(student_id: str) -> list[dict]:
    return _query("SELECT p.id, p.name, p.age, p.presentation FROM teacher_patients p JOIN enrollments e "
                  "ON p.teacher_id=e.teacher_id WHERE e.student_id=? ORDER BY p.rowid DESC", (student_id,))


def assigned_patient(student_id: str, patient_id: str) -> dict | None:
    rows = _query("SELECT p.* FROM teacher_patients p JOIN enrollments e ON p.teacher_id=e.teacher_id "
                  "WHERE e.student_id=? AND p.id=?", (student_id, patient_id))
    return rows[0] if rows else None


def local_teacher() -> dict:
    import secrets

    with _lock, _db() as conn:
        teacher = conn.execute("SELECT id, name, class_code FROM teachers WHERE id=?", ("local-teacher",)).fetchone()
        if not teacher:
            conn.execute("INSERT INTO teachers VALUES (?, ?, ?, ?)",
                         ("local-teacher", "Teacher", secrets.token_hex(32), secrets.token_hex(5).upper()))
            teacher = conn.execute("SELECT id, name, class_code FROM teachers WHERE id=?", ("local-teacher",)).fetchone()
        return dict(teacher)


def teacher_student_progress(teacher_id: str, student_id: str) -> dict | None:
    with _lock:
        conn = _db()
        student = conn.execute("SELECT student_id AS id, display_name, joined_at FROM enrollments "
                               "WHERE teacher_id=? AND student_id=?", (teacher_id, student_id)).fetchone()
        if not student:
            return None
        rows = conn.execute(
            "SELECT s.id, s.patient_name, s.patient_age, s.started_at, s.ended_at, r.json AS report "
            "FROM sessions s LEFT JOIN reports r ON r.session_id=s.id "
            "WHERE s.student_id=? AND s.started_at>=? AND s.mode IN ('voice','text') "
            "ORDER BY s.started_at DESC, s.id DESC", (student_id, student["joined_at"])).fetchall()
        return {**dict(student), "sessions": [dict(row) for row in rows]}
