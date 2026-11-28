# How we work without collisions
*Read this before your first commit. It goes with ROADMAP.md.*

## 0. The rule that prevents most problems
**One person (the integrator) builds the repo skeleton on `main` tonight. Nobody creates a branch before that skeleton is pushed.**
If four people each create `main.py`, `requirements` and `web/` on their own branches, the first merge breaks everything.

Integrator: **Saeb** (confirmed). Breaks ties, runs the merge windows, owns `main`.

---

## 1. Ownership map (every file has exactly one owner)

| Path | Owner | Others may |
|---|---|---|
| `contracts/` (schemas, events, API models) | P2 | read only; propose changes in chat |
| `cases/`, `personas/` | P2 | read only |
| `engine/` (gate, trust, rater, text-mode patient, **all prompts**) | P2 | read only |
| `voice/` (token endpoint, latency logging) | P1 | read only |
| `web/src/voice/` (WebRTC hook `useRealtimeSession`) | P1 | P4 imports the hook, never edits it |
| `web/` (everything else) | P4 | read only |
| `db/` (schema + **all** write/read functions) | P3 | call the functions, never write SQL yourself |
| `eval/`, `grader/`, `fixtures/` | P3 | read only |
| `llm.py` (every LLM call, tracing, cost) | P3 | call it, never call the OpenAI SDK directly |
| `app/main.py`, `pyproject.toml`, `web/package.json`, `.env.example`, `.gitattributes`, lint config | Integrator | ask in chat |

---

## 2. The 12 seams and how we handle each

| # | Seam (where people overlap) | Risk | Rule |
|---|---|---|---|
| 1 | **Contracts** | P2 changes a schema → P1, P3, P4 break | **v1 frozen at 01:45** after a 10-min review by all four. Changes later only as `v2` fields (add, never rename or remove), announced in chat |
| 2 | **FastAPI `main.py`** | 3 backend people register routes in one file | Integrator creates `main.py` tonight; it already imports `voice/router.py`, `engine/router.py`, `grader/router.py`. **Nobody edits `main.py` after that.** You only edit your own router |
| 3 | **WebRTC code in the browser** | Voice (P1) and UI (P4) both live in `web/` | P1 owns `web/src/voice/` only. Interface: `useRealtimeSession()` → `{start, stop, pushToTalk, status, onEvent}`. P4 only calls it |
| 4 | **Session state** (trust, unlocks) | Several people keep their own copy | **Engine (P2) owns live session state in memory.** Others read it through `engine.get_session(id)`. DB is persistence only |
| 5 | **Database writes** | Several people write SQL | Only `db/` functions write: `db.log_turn`, `db.log_unlock`, `db.log_trust`, `db.log_latency`, `db.save_report`. P3 writes them tonight as stubs |
| 6 | **Prompts** | P3 tunes after eval, P2 edits at the same time | **Only P2 edits prompts.** P3 posts eval findings; P2 applies them. One prompt version per eval run (prompt version saved with results) |
| 7 | **Trust → voice behaviour** | Who sends `session.update` to Realtime? | Engine emits SSE event `persona_update{instructions}`; P1's hook applies it. P2 never touches voice code, P1 never writes behaviour text |
| 8 | **Text-mode patient** | P1 (text fallback) and P3 (eval) each build their own | **One function:** `engine.text_turn(session_id, student_text)` by P2. Fallback and eval both use it, so eval tests the real thing |
| 9 | **Mock data** | P4 and P3 invent different mock formats | Fixture format = the recorded SSE event log from `contracts/events.py`. P4 writes the first one by hand from the contract; P3 replaces it with real recordings |
| 10 | **API key** (one key, capped) | Eval runs eat the budget or hit rate limits during a demo | Key only in `.env` (never committed). Eval needs `--confirm` + max N runs. **No eval runs during checkpoints, mentor visits or demos.** Cost per run logged by `llm.py` |
| 11 | **Dependencies** | Everyone edits `pyproject.toml` / `package.json` → conflicts | Integrator adds expected deps tonight (fastapi, uvicorn, pydantic, openai, langfuse, httpx, pytest; React, Vite, Tailwind). New dep = message the integrator, who adds it on `main` |
| 12 | **Windows vs Mac** | Line endings + auto-formatting rewrite whole files → fake conflicts | `.gitattributes` with `* text=auto eol=lf`; ruff (Python) + prettier (web) set up tonight, format only your own files |

---

## 3. Who waits for whom (and how not to wait)

| Needs | From | Until it exists, use |
|---|---|---|
| P1 needs `/recall` | P2 | stub router returning a fixed line |
| P3 needs `engine.text_turn` | P2, by ~03:00 | stub that echoes a canned patient answer |
| P4 needs SSE events | P2 / P1 | `MOCK=1` with a hand-written fixture |
| P2 needs the rater model call | P3's `llm.py` | P3 ships `llm.py` first, before 02:00 |
| Grader needs unlock logs | P2 + P3 db | fixture session |

Nobody is ever blocked. You code against the contract + stub, then swap.

---

## 4. Merge windows (no free-for-all on `main`)
- Every 2 hours on the hour: **13:00, 15:00, 17:00, 19:00, 21:00, 23:00, 01:00**, plus tonight at 03:30.
- **Order:** P2 (contracts/engine) → P3 (db/llm/eval) → P1 (voice) → P4 (web). Each waits for the previous person's "merged ✅" in chat.
- Before merging: `git merge main` into your branch, run `python scripts/smoke.py` (MOCK end-to-end) and the frontend build. Green → merge. Red → fix on your branch, skip this window.
- **Whoever breaks `main` fixes it immediately**, before anything else.
- After a merge, everyone runs `git merge main` into their branch.

---

## 5. Communication
- One chat channel. Posting is required for: schema change requests, new dependencies, "merged ✅", "main is broken", and starting an eval run.
- Standups (max 10 min): 09:00, 13:00, 19:00, 01:00. Each person says: done / next / blocked.
- If you need to touch a file you don't own: ask the owner, don't edit.

## 6. Tonight, in this order
1. Integrator pushes the skeleton to `main`: folders, `main.py` with the 3 routers, stubs, `.env.example`, `.gitattributes`, lint config, deps, `scripts/smoke.py`, web scaffold.
2. P2 pushes `contracts/` v0 → 10-min review by everyone → v1 frozen at 01:45.
3. P3 pushes `llm.py` + `db/` stubs.
4. **Only then** does everyone create their branch (`p1-voice`, `p2-engine`, `p3-eval`, `p4-web`) from the new `main`.

## 7. Enforcement (set up once per clone)
- `CLAUDE.md` (Claude Code) and `AGENTS.md` (Codex) hold the same rules for AI agents. Start every AI session with: "Read CLAUDE.md and follow it."
- A pre-commit hook blocks commits that touch files outside your branch's folders. Activate it once after cloning:
  `git config core.hooksPath .githooks`
- Test it: try committing a file you don't own. It must be refused.
