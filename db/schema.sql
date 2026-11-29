-- Owner: P3. Only db/store.py talks to this database.
CREATE TABLE IF NOT EXISTS students (
  id TEXT PRIMARY KEY,
  name TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  student_id TEXT,
  case_id TEXT,
  persona_id TEXT,
  mode TEXT,                 -- voice | text | eval
  started_at TEXT DEFAULT (datetime('now')),
  ended_at TEXT,
  patient_name TEXT,
  patient_age INTEGER,
  persona_label TEXT,
  comfort_start INTEGER,
  patient_left INTEGER NOT NULL DEFAULT 0,
  assessment_stale INTEGER NOT NULL DEFAULT 0
);

-- Every utterance. role: student | patient. Student questions and patient statements are logged
-- separately from gate results, because an unlocked fact does not prove it was asked or spoken.
CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT,
  idx INTEGER,
  role TEXT,
  text TEXT,
  t TEXT DEFAULT (datetime('now')),
  occurred_at TEXT,
  recorded_at TEXT,
  source TEXT,
  delivery_status TEXT,
  association_status TEXT,
  event_id TEXT
);

-- Gate requests and results (recall calls).
CREATE TABLE IF NOT EXISTS unlocks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT,
  turn_idx INTEGER,
  topic TEXT,
  fact_id TEXT,              -- NULL if no fact returned
  stage TEXT,                -- vague | partial | full | evasive | none
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS trust_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT,
  turn_idx INTEGER,
  value REAL,
  delta REAL,
  reason TEXT,
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS comfort_events (
  session_id TEXT NOT NULL REFERENCES sessions(id),
  student_turn_id INTEGER NOT NULL REFERENCES turns(id),
  before INTEGER NOT NULL CHECK (before BETWEEN 1 AND 10),
  after INTEGER NOT NULL CHECK (after BETWEEN 1 AND 10),
  reaction TEXT NOT NULL,
  PRIMARY KEY (session_id, student_turn_id)
);

-- Suspected problems for human review (invented fact, contradiction, leak).
CREATE TABLE IF NOT EXISTS flags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT,
  turn_idx INTEGER,
  type TEXT,
  detail TEXT,
  reviewed INTEGER DEFAULT 0,
  confirmed INTEGER,         -- human verdict: 1 real, 0 false alarm, NULL not reviewed
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS latency (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT,
  turn_idx INTEGER,
  ms REAL,                   -- end of student speech -> first patient audio
  path TEXT,                 -- realtime | chain | text
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS reports (
  session_id TEXT PRIMARY KEY,
  json TEXT,
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS llm_calls (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT,
  purpose TEXT,              -- patient | rater | grader | sim_student | checker | extractor
  provider TEXT,
  model TEXT,
  input_tokens INTEGER,
  output_tokens INTEGER,
  ms REAL,
  cost_usd REAL,             -- NULL when prices are not configured (we never guess prices)
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS eval_runs (
  id TEXT PRIMARY KEY,
  prompt_version TEXT,
  config_json TEXT,
  results_json TEXT,
  t TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS assessment_inputs (
  session_id TEXT PRIMARY KEY REFERENCES sessions(id),
  snapshot TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment_stages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  stage TEXT NOT NULL,
  output_json TEXT NOT NULL,
  request_json TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS assessment_lab_runs (
  id TEXT PRIMARY KEY,
  input_json TEXT NOT NULL,
  report_json TEXT
);

CREATE TABLE IF NOT EXISTS assessment_leases (
  session_id TEXT PRIMARY KEY,
  token TEXT NOT NULL,
  expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS coaching_reflections (
  session_id TEXT PRIMARY KEY,
  reflection_json TEXT NOT NULL,
  updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS teachers (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  key_hash TEXT UNIQUE NOT NULL,
  class_code TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS enrollments (
  student_id TEXT PRIMARY KEY,
  teacher_id TEXT NOT NULL REFERENCES teachers(id),
  display_name TEXT NOT NULL,
  joined_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS enrollment_teacher ON enrollments(teacher_id);

CREATE TABLE IF NOT EXISTS teacher_patients (
  id TEXT PRIMARY KEY,
  teacher_id TEXT NOT NULL REFERENCES teachers(id),
  name TEXT NOT NULL,
  age INTEGER NOT NULL,
  presentation TEXT NOT NULL,
  personality TEXT NOT NULL,
  symptoms TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS patient_teacher ON teacher_patients(teacher_id);
