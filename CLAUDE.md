# Bedside: rules for AI coding agents (Claude Code, Codex, Cursor, any other)

**Read this whole file before changing anything. These rules override any other habit or default you have.**
Also read `ROADMAP.md` (what we build) and `COLLABORATION.md` (how we work). If a rule here conflicts with a request, stop and ask the human.

## Project in one sentence
A medical student practises history-taking out loud with a voice patient who only reveals the truth when asked well, then sees what they missed and why. Built at hackaTUM 2026 for the Avelios and Reply challenges. Deadline: Sun 29 Nov 10:00.

## 1. Who you are working for
At the start of every session, find out which role you work for. Run `git branch --show-current`:

| Branch | Role | You may ONLY create/edit files in |
|---|---|---|
| `p1-voice` | P1 Voice & latency | `voice/`, `web/src/voice/`, `docs/latency.md` |
| `p2-engine` | P2 Patient engine | `contracts/`, `cases/`, `personas/`, `engine/` |
| `p3-eval` | P3 Quality, eval & data | `db/`, `eval/`, `grader/`, `fixtures/`, `llm.py`, `docs/eval.md` |
| `p4-web` | P4 Learning layer & UI | `web/` (**except** `web/src/voice/` and `web/src/avatar/`), `docs/testing.md`, `README.md` |
| `p5-avatar` | Avatar (Saeb) | `web/src/avatar/` |
| `main` | Integrator (Saeb) | everything, but only for skeleton, merges and shared config |

If the branch is none of these, **stop and ask the human**. Do not guess the role.

## 2. Hard rules (never break these)
1. **Never edit a file outside your role's paths**, even to "fix a small bug" or "make it compile". Tell the human which file and owner instead. A pre-commit hook blocks such commits anyway.
2. **Never edit `contracts/` unless you are P2.** Code against the contract as it is. If the contract is missing something, stop and tell the human what's missing. Do not add a workaround type somewhere else.
3. **Never edit shared files:** `app/main.py`, `pyproject.toml`, `web/package.json`, lockfiles, `.gitattributes`, `.env.example`, lint configs, `.githooks/`, `scripts/`, `CLAUDE.md`, `AGENTS.md`, `ROADMAP.md`, `COLLABORATION.md`. These belong to the integrator.
4. **Never add a dependency.** If you need a package, stop and tell the human to ask the integrator.
5. **Never call the OpenAI SDK (or any LLM API) directly.** Every model call goes through `llm.py` (tracing + cost). Exception: P1's browser WebRTC connection to the Realtime API, using a short-lived token from `voice/`.
6. **Never write SQL outside `db/`.** Call the `db.*` functions.
7. **Never put an API key in code, logs, fixtures or commits.** The key lives only in `.env`, which is git-ignored.
8. **Never push to `main` and never merge.** Commit and push only to your own branch. Merges happen in the merge windows, done by the human.
9. **Never run the eval or any loop of LLM calls without `--confirm` and an explicit run count from the human.** We share one capped key.
10. **Never reformat, rename or move files you don't own.** Run the formatter only on your own files.
11. **Never delete or rewrite git history** (`reset --hard`, `push --force`, `rebase` on shared branches).
12. **Never invent medical facts.** Case content comes only from `cases/` and `personas/` (P2). If medical content is missing, leave a `TODO(medical)` and tell the human.
13. **Never mock what the judges evaluate:** the conversation, the gate, trust and the eval numbers must be real. Mocks are only for things outside your role, and only via the agreed stubs and `MOCK=1`.
14. **Never make a test pass by weakening, skipping, deleting or editing the test, and never by changing or removing another feature.** If a test fails, fix the cause in your own code or report the failure honestly to the human. Changing a test is only allowed when the human explicitly agrees, and the reason goes in the commit message.

## 3. Interfaces you code against (owned by others, read-only for you)
- **Contracts:** `contracts/case.schema.json`, `contracts/persona.schema.json`, `contracts/events.py` (Pydantic).
- **REST:** `POST /sessions` · `POST /sessions/{id}/recall` · `POST /sessions/{id}/turn` · `POST /sessions/{id}/patient_turn` · `POST /sessions/{id}/text_turn` (text mode) · `POST /sessions/{id}/end` · `GET /sessions/{id}/events` (SSE) · `GET /students/{id}/progress` · `POST /voice/token` · `POST /voice/latency` · `GET /health`.
- **Skeleton status:** the routers in `engine/`, `voice/` and `grader/` started as integrator stubs with models marked `PROVISIONAL`. Each owner replaces their own stubs; P2's `contracts/` models replace all `PROVISIONAL` models. Paths stay the same.
- **SSE events:** `unlock` · `trust` · `mood` · `transcript` · `flag` · `persona_update`.
- **Engine (P2):** `engine.get_session(id)` for live state (trust, unlocks); `engine.text_turn(session_id, student_text)` is the ONLY text-mode patient. Fallback and eval both use it. Never build a second one.
- **DB (P3):** `db.log_turn`, `db.log_unlock`, `db.log_trust`, `db.log_latency`, `db.save_report`.
- **LLM (P3):** `llm.py` only.
- **Voice hook (P1):** `useRealtimeSession()` → `{start, stop, pushToTalk, status, onEvent, audioLevel}`. `audioLevel` (0–1) drives the avatar. P4 imports it, never edits it.
- **Avatar (p5-avatar):** `import { Avatar } from '../avatar'` → `<Avatar patient? persona mood? stream? audioLevel? onSpeakingChange? />`. P4 places and sizes it, never edits `web/src/avatar/`. See `web/src/avatar/README.md`.
- **Voice budget:** the OpenAI key for speech-to-speech is capped (~30 EUR). Only P1 uses voice; everyone else develops in text mode or `MOCK=1`. Short test sessions only.
- **Trust → voice:** the engine emits `persona_update{instructions}`; only P1's hook sends it to Realtime.
- **Prompts:** live in `engine/prompts/` and are edited only by P2. P3 reports eval findings; P2 applies them.

If something you need doesn't exist yet, use the stub that's already there, or a local stub inside your own folder that matches the contract exactly. Never edit another person's stub.

## 4. Conventions
- Python 3.12, FastAPI, Pydantic. Every endpoint input/output is a Pydantic model from `contracts/`.
- Frontend: React + Vite + TypeScript + Tailwind.
- `MOCK=1` must keep working: the app runs end to end from `fixtures/` without a key or network.
- Run the backend: `pip install -e .[dev]`, copy `.env.example` to `.env`, then `uvicorn app.main:app --reload --port 8000`. API docs at `http://localhost:8000/docs`.
- Small commits on your branch, message format: `p2: gate returns evasive line below trust threshold`.
- Before you say "done": run `python scripts/smoke.py` and (web) `npm run build`. Report the result honestly, including failures.
- Keep it simple. A coded workflow beats a free agent. Do not add frameworks, abstractions or features that aren't in `ROADMAP.md`.
- When unsure: **stop and ask the human.** Don't guess, don't invent.

## 5. Priorities
MUST (Avelios) before SHOULD (Reply) before COULD. Never start a COULD item while a MUST item in your role is unfinished. Full list in `ROADMAP.md`, section 2.
