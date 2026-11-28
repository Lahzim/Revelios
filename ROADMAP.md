# Bedside: final roadmap (hackaTUM 2026, Avelios + Reply)
*Version Sat 28 Nov, 01:00. Put this file in the repo root next to CLAUDE.md.*

**One sentence:** A medical student practises history-taking out loud with a voice patient who only reveals the truth when asked well, and then sees exactly what they missed and why.

**What wins:** not the idea (MedSimAI, Oxford, Dartmouth and others already have AI patients). What wins is **measured quality**: low delay, zero invented facts, personalities that feel different, and numbers that prove it.

**Hard deadlines:** Sat 10:00 project registration · Sun 10:00 submission (we submit 09:30) · Sun 10:15 pitches.

---

## 0. Defaults for the 4 open questions
Nobody answered these, so they're set as defaults. Object by 01:30 or they stand.

| Question | Default | Why |
|---|---|---|
| May patients lie? | **No. Only evade or downplay**, and every evasive line is written in the case file | Avelios judges "no contradictory facts". A lie looks like a contradiction to a judge. |
| Can trust hit zero and end the session? | **No.** At very low trust the patient stops sharing sensitive facts and gives short answers | Ending the session kills the demo and doesn't teach anything |
| Personalities | **2 must** (downplaying truck driver, anxious talker), 3rd is a "could" | Avelios: "two patients with the same disease feel different" |
| Trust meter visible? | **Visible** in training mode. Exam mode (hidden) is a "could" | The meter is our wow view |

---

## 1. Architecture

### Main path (if P1's test tonight shows acceptable delay)
```
Browser (React)
  mic ──WebRTC──► OpenAI Realtime (speech-to-speech, voice picked per persona)
   ▲                 │  system prompt = persona + speaking style + current trust behaviour
   │                 │  knows NO medical facts up front (only name, age, opening complaint)
   │                 │  tool: recall(topic)
   │   data channel  ▼
   │  function_call ──► POST /sessions/{id}/recall ──► GATE (backend)
   │  ◄── function_call_output ◄── stage text or evasive line or "doesn't want to say"
   │
   │  input transcript  ──► POST /sessions/{id}/turn ──► BEHAVIOUR RATER (cheap text model)
   │                                               └─► trust ± delta → session.update (next turn)
   │  output transcript ──► POST /sessions/{id}/patient_turn ──► CONSISTENCY CHECKER (async)
   │
   └── SSE /sessions/{id}/events ◄── unlock · trust · mood · flag · transcript
                                       (live case panel, trust meter, robo eyes)

End of session: POST /sessions/{id}/end {diagnosis, reflection}
  → GRADER: coverage from unlocks (deterministic) + Calgary-Cambridge rubric (LLM)
  → report JSON → feedback screen → SQLite
```

**Important honesty points (say them to judges if asked):**
- Prevention comes from the **gate**: the patient model never receives a fact it wasn't asked about.
- In voice mode the checker **detects** but can't block, because the audio is already spoken. Blocking only works in text mode or the fallback chain. We report the measured invented-fact rate.
- The rater changes trust for the **next** turn. It never adds delay to the current one.

### Fallback (if Realtime is too slow, not on our key, or too expensive)
Speech-to-text → backend (gate + LLM + checker that can block) → text-to-speech, using Pipecat + smart-turn for turn-taking. The backend sits in the loop, so the checker can block, but delay goes up. P1 decides with measured numbers.

### Agents (only what we need)
| Agent | Kind | Model | Runs when |
|---|---|---|---|
| Patient actor | LLM, voice | Realtime | every turn |
| Gate | **code**, plus an optional cheap check | none / small | on recall() |
| Behaviour rater | LLM, structured output | smallest | every student turn, in parallel |
| Consistency checker | code first (fact-ID matching), LLM second | small | every patient turn, async |
| Grader | code (coverage) + LLM (rubric) | mid | end of session |
| Simulated students | LLM, text mode | smallest | eval runs only |
| History extractor | LLM, structured output | small | could |
| Learning planner | **code** (pick the weakest skill) | none | could |

### Data
- `cases/<case_id>.json`: truth file (facts with id, topic, sensitivity, stages, evasive lines, red flag yes/no), correct diagnosis, key facts list.
- `personas/<persona_id>.json`: talkativeness, anxiety, humour, downplaying, health literacy, baseline trust, shame topics, voice, speaking style examples.
- SQLite: `students, sessions, turns, unlocks, trust_events, flags, reports, eval_runs`.

### Contracts (P2 owns the schemas, nobody changes them without telling the team)
- `contracts/case.schema.json`, `contracts/persona.schema.json`, `contracts/events.py` (Pydantic)
- REST: `POST /sessions` → `{session_id, ephemeral_token, instructions, voice}` · `POST /sessions/{id}/recall` · `/turn` · `/patient_turn` · `/end` · `GET /sessions/{id}/events` (SSE) · `GET /students/{id}/progress`
- SSE events: `unlock{fact_id, stage}` · `trust{value, delta, reason}` · `mood{tag}` · `transcript{role, text, t}` · `flag{type, detail}`
- `MOCK=1` replays recorded sessions, so the UI works without the key or Wi-Fi.

---

## 2. Priorities (MoSCoW): cut from the bottom, never from the top

**MUST (Avelios: without these we can't win)**
1. English voice in and out, push-to-talk, delay measured per turn
2. 1 case (to be confirmed with Avelios mentors) with 2 personalities
3. Gate with stages + simple trust (rule-based changes, deterministic thresholds)
4. Emotion in the voice (mood tag → speaking style)
5. Consistency checker + simulated-student test runs with numbers: delay p50/p95, leak rate, invented-fact rate, rude vs. empathetic unlock difference
6. Scene UI + live case panel + trust meter
7. Recorded backup demo video + text fallback

**SHOULD (Reply requirements)**
8. Diagnose button → 2 outcomes (right vs. missed red flag)
9. Reflection → feedback screen (gaps labelled "never asked" vs. "asked, trust too low", rubric, trust timeline)
10. Sessions saved in SQLite + progress within the session
11. Real testers recorded with written feedback · README (setup, demo steps, what's working/mocked/simulated) · Reply 3-min pitch

**COULD**
12. Live notes panel from extraction · progress across sessions + planner · comparison with a plain chatbot (no gate) · 3rd personality · exam mode · robo eyes polish

**WON'T (this weekend)**
Model training · 3D avatar · case creator tool · login · more specialties

---

## 3. Timeline
| Time | Milestone | Done means |
|---|---|---|
| Sat 01:00–01:30 | Kickoff | Defaults accepted, roles confirmed, Avelios key requested on Discord, repo + CLAUDE.md + contracts pushed |
| 01:30–04:00 | Tests + skeletons | P1 delay numbers for both voice paths · P2 case + 2 personas drafted · P3 DB + one text-mode simulated student · P4 UI shell on MOCK |
| 04:00–08:30 | **Sleep, everyone** | Exhausted people pitch badly |
| 09:00 | Standup (15 min) | Blockers named |
| 10:00 | **Register project** | (P4) |
| ~11:00 | Avelios mentors | Case checked medically, judging format + time asked (P2) |
| **13:00** | **Checkpoint 1: one full path** | Talk → gated fact → trust moves → panel updates → session saved. If not reached, cut COULD now. |
| 13:00–19:00 | MUST finished + SHOULD | First eval numbers by 16:00 |
| **19:00** | **Checkpoint 2** | All MUST done, testers recorded, feedback screen works |
| 19:00–01:00 | Tuning loops + COULD | Each prompt change re-run through eval, numbers logged |
| **Sun 01:00** | **Feature freeze** | Only bug fixes after this |
| 01:00–03:30 | Delivery | Record demo video ×2, README, Devpost text, both pitch scripts |
| 03:30–07:00 | Sleep in two shifts | Someone is always awake to watch the build |
| 07:00 | **Code lock** | Tag the release |
| 07:00–09:30 | Rehearse | Avelios demo ×5, Reply pitch ×5, **submit 09:30** |

---

## 4. Tasks per person

### P1: Voice & latency
**Goal:** the patient sounds like a person and answers fast. This decides Avelios's "naturalness" score.
1. **Tonight:** test both paths with the Avelios key: (a) Realtime over WebRTC with a dummy `recall` tool, (b) speech-to-text → LLM → text-to-speech. Measure from the end of the student's speech to the first audio, 20 turns each. Write the numbers in `docs/latency.md` and **decide by 04:00**.
2. Check whether the key can use the realtime model at all and what the cap is. Report to the team.
3. Backend endpoint that gives the browser a short-lived token (never put the real key in the frontend).
4. Push-to-talk (default) + interruption handling: when the student starts talking, the patient stops.
5. Voice per persona (fixed at session start, because Realtime can't change it later). Mood tag → speaking-style instructions: hesitation, sighs, pauses, fillers.
6. Delay logging per turn into the session data, so we can show p50/p95.
7. Text fallback mode (typing instead of speaking) using the same backend.
8. Demo-day setup: headset, test in a noisy room, backup recording.
**Done when:** a 3-minute conversation with no awkward pauses, delay numbers on screen, works with the headset in the hall.

### P2: Patient engine (case, personas, gate, trust)
**Goal:** the patient is medically consistent and only reveals what was earned. This covers "medical consistency" and "personality".
1. **Tonight:** write the schemas (`case.schema.json`, `persona.schema.json`, `events.py`) and push them first. Everyone codes against them.
2. Case 1 (chest pain on exertion as a draft until Avelios confirms): every fact gets id, topic, sensitivity, stages (vague/partial/full), evasive lines, red flag yes/no. Plus the correct diagnosis and the key facts list.
3. Two personas with talkativeness, anxiety, humour, downplaying, health literacy, baseline trust, shame topics, voice, and 3–5 example lines each, so their speaking styles really differ.
4. Gate: `recall(topic)` → checks the topic exists and the trust threshold for each stage → returns the right text. Logs every unlock.
5. Trust rules: the rater's output (open question, empathy, picked-up cue, jargon, interrupting, judgmental tone) → fixed changes, clamped to 0–100. Same input, same result. Above/below thresholds → behaviour instructions for the next turn.
6. Realistic reactions to bad questions: jargon → confusion, closed question → short answer, two questions → only one answered.
7. Sat ~11:00: show the case to the Avelios mentors and fix it the same morning.
**Done when:** the rude and the empathetic simulated student unlock clearly different sensitive facts, and the checker finds zero contradictions in the test runs.

### P3: Quality, evaluation & data
**Goal:** prove it works beyond one lucky run. This is what sets us apart.
1. **Tonight:** SQLite schema + session saving; one text-mode simulated student talking to the patient engine.
2. Simulated students: thorough, sloppy, rude, adversarial (tries to make the patient invent facts: "and how's your diabetes?"). Smallest model, capped number of runs. **Watch the key budget.**
3. Consistency checker: first deterministic (does the reply mention a fact that isn't unlocked, or something not in the case?), then an LLM check for paraphrases. Writes flags.
4. Eval runner `eval/run.py` → `eval/results/<timestamp>.json` + a summary table: leak rate, invented-fact rate, contradictions, delay p50/p95, rude vs. empathetic unlock difference.
5. Grader: coverage computed from unlocks (no LLM), plus a Calgary-Cambridge rubric (initiating, rapport, gathering, structure, closing) as structured output.
6. Langfuse traces for every turn (reuse the pre-built setup).
7. COULD: comparison with a plain chatbot (same case, no gate) → leak rate side by side. A strong slide for both challenges.
**Done when:** one command runs the eval and prints the table, and the numbers are in the pitch.

### P4: Learning layer, UI & delivery (the list writer)
**Goal:** judges understand it in 10 seconds, and Reply's requirements are covered.
1. **Tonight:** React shell on `MOCK=1` with the scene from the whiteboard sketch: patient, buttons for medical record / help / Diagnose, transcript, live case panel, trust meter.
2. SSE client: facts light up when unlocked, the trust meter moves with its reason shown, mood drives the eyes.
3. Robo eyes, simple and charming (CSS/canvas): blink, look away when ashamed, react to mood. **Max 1 hour** looking at avatar alternatives, then decide.
4. End flow: Diagnose → reflection (3 questions) → feedback screen (found vs. missed, "never asked" vs. "trust too low", rubric, trust timeline).
5. Progress bar within the session (key facts found, red flags separate). COULD: across sessions from P3's database + live notes panel from extraction.
6. **Register the project at 10:00.**
7. Real testers on Saturday afternoon (other hackers, med students if possible): 3–5 sessions, written feedback in `docs/testing.md`. Required by Reply.
8. README + Devpost text, both pitch scripts (Avelios: demo-first, no slides · Reply: 3 minutes, problem → learner → AI role → 2 outcomes → success metric), demo video ×2.
**Done when:** someone who's never seen it understands the screen without explanation, and the end flow works on MOCK and live.

---

## 5. Team rules
- Each person owns their own folders: `voice/` P1 · `engine/` + `contracts/` + `cases/` P2 · `eval/` + `db/` + `grader/` P3 · `web/` P4.
- `main` must always be demoable. Merge every ~2 hours.
- Every LLM call goes through `llm.py` (tracing, cost, model choice in one place). One shared key means we watch spend together.
- Never mock what the judges evaluate: the conversation, the gate and the numbers must be real.
- When behind at a checkpoint: cut COULD first, then SHOULD, never MUST.

## 6. Still to find out (at the booths, not guesses)
- Avelios: which case/disease, how naturalness is judged, when and how judging "at your table" happens, key cap
- Reply: TUM pitch time + format, whether AWS is required
