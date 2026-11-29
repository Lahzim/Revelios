<p align="center">
  <img src="docs/cover.jpg" alt="Revelios: a virtual patient, Sarah Carter, speaking to a medical student" width="100%">
</p>

# Revelios

**A voice virtual patient that helps medical students practise taking a patient history.**

The student talks to a virtual patient out loud. The patient reveals information only when asked well. Afterwards the student sees which topics they covered, which they missed, and what the evidence shows. Built at hackaTUM 2026 for the Avelios and Reply challenges.

> Hackathon prototype. Not a validated assessment tool, and not for clinical use.

## What it does

1. **Interview.** The student speaks (or types) to a patient persona. The patient knows only their name, age and opening complaint, and reveals more only when the question is good.
2. **Recall gate.** The patient's medical facts sit behind a backend gate. The patient can only answer from facts the gate releases, with staged answers (vague, partial, full) or an evasive line.
3. **Conclusion.** The student states a working diagnosis and a question they would ask differently.
4. **Feedback.** The grader compares the recorded questions and patient statements with the case's key topics, and shows the evidence and any uncertainty.
5. **Progress.** Sessions are saved, and progress is shown across attempts without revealing unrevealed case facts.

## Status

| Part | State |
|---|---|
| Conversation flow, recall gate, case and persona data | Working |
| SQLite session logging and end-of-session report | Working |
| Voice interview (speech-to-speech) | Working on a shared, capped key |
| Mock mode (`MOCK=1`), no key and no network | Working; voice endpoints return 503 |
| Trust and mood scores | Experimental |
| Automated consistency checker | Detects, but cannot block, in voice mode |
| Simulated-student evaluation runs | Optional; limited by key budget |

## Specifications

### Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic 2.7+, Uvicorn |
| LLM and voice | OpenAI SDK 1.50+ (speech-to-speech via Realtime, WebRTC); OpenRouter as an alternative text provider |
| Storage | SQLite (`db/schema.sql`) |
| Frontend | React, Vite, TypeScript, Tailwind CSS |
| Tests and lint | pytest 8+, ruff (line length 120), `scripts/smoke.py` |

### Requirements

- Python 3.12 or newer
- Node.js 20.19 or newer, or 22.12 or newer
- An OpenAI key (`OPENAI_API_KEY`) or an OpenRouter key (`OPENROUTER_API_KEY` with `LLM_PROVIDER=openrouter`). Not needed in mock mode.

### Ports and endpoints

| Service | Address |
|---|---|
| Backend | `http://localhost:8000` (API docs at `/docs`) |
| Frontend (Vite) | `http://localhost:5173`; `/api/*` is proxied to the backend |
| Health check | `GET /health` returns `{ok, mock}` |

### Main API

| Method and path | Purpose |
|---|---|
| `POST /sessions` | Create an interview session |
| `POST /sessions/{id}/recall` | Gated fact lookup; returns a stage or an evasive line |
| `POST /sessions/{id}/turn`, `/patient_turn`, `/text_turn` | Student and patient turns |
| `POST /sessions/{id}/end` | End the session and produce the report |
| `GET /students/{id}/progress` | Progress across sessions |

### Repository layout

| Folder | Purpose |
|---|---|
| `app/` | FastAPI entry point (`app/main.py`) that mounts the routers |
| `engine/` | Patient engine: sessions, recall gate, prompts (`engine/prompts/`) |
| `voice/` | Realtime voice token and latency logging |
| `grader/` | End-of-session grading, feedback and assessment pipeline |
| `db/` | SQLite schema and storage functions |
| `eval/` | Assessment metrics and evaluation scripts |
| `cases/` | Case files: truth facts, disclosure stages, red flags |
| `fixtures/` | Recorded mock data, including saved failure cases |
| `web/` | React frontend |
| `scripts/smoke.py` | End-to-end smoke test on mock data |
| `docs/` | Evaluation notes, conversation storage notes, this cover |

## Getting started

### Backend

```bash
pip install -e .[dev]
cp .env.example .env          # add your key, or skip for mock mode
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd web
npm ci
npm run dev                   # http://localhost:5173
```

### Mock mode (no key, no voice)

```bash
MOCK=1 uvicorn app.main:app --reload --port 8000     # PowerShell: $env:MOCK="1"
```

### Environment

- Keep keys in `.env` only. `.env` is git-ignored. Never commit keys.
- `FRONTEND_ORIGIN` sets the allowed CORS origin (default `http://localhost:5173`).
- The shared speech-to-speech key is capped. Keep test calls short.

## Checks before merging

```bash
python scripts/smoke.py       # must print GREEN
cd web && npm run build       # the >500 kB chunk warning from the avatar engine is expected
```

## Known limits

- The gate limits which facts are returned. It does not guarantee appropriate tool calls, and it does not prevent invented facts.
- In voice mode the consistency checker can detect a problem but cannot block it, because the audio has already played. Blocking works only in text mode.
- A returned fact is not proof that it was spoken or understood. Uncertain coverage is marked for human review.
- Case content must be reviewed by a medical mentor before it is presented as accurate.

## Team and workflow

- Each person owns their folders: `engine/`, `contracts/` and `cases/` (P2); `eval/`, `db/` and `grader/` (P3); `voice/` (P1); `web/` (P4).
- Work on your own branch. Merge into `main` only after `scripts/smoke.py` passes.
- Enable the commit hook once per clone: `git config core.hooksPath .githooks`
- AI agents follow `CLAUDE.md` and `AGENTS.md`.

## Licence

Not yet decided.
