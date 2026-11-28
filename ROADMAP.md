# Bedside: final roadmap (hackaTUM 2026, Avelios + Reply)
*Version Sat 28 Nov, 01:00. Put this file in the repo root next to CLAUDE.md.*

**One sentence:** A medical student practises history-taking out loud with a voice patient who only reveals the truth when asked well, and then sees exactly what they missed and why.

**What wins:** a believable patient, a complete learning loop and honest evidence: responsive voice, consistent facts, distinct personalities and measured results with sample sizes.

**Hard deadlines:** Sat 10:00 project registration · Sun 10:00 submission (we submit 09:30) · Sun 10:15 pitches.

---

## 0. Defaults for the 4 open questions
Nobody answered these, so they're set as defaults. Object by 01:30 or they stand.

| Question | Default | Why |
|---|---|---|
| May patients lie? | **No. Only evade or downplay**, and every evasive line is written in the case file | Avelios judges "no contradictory facts". A lie looks like a contradiction to a judge. |
| Can trust hit zero and end the session? | **No.** At very low trust the patient stops sharing sensitive facts and gives short answers | Ending the session kills the demo and doesn't teach anything |
| Personalities | **2 must** (downplaying truck driver, anxious talker), 3rd is a "could" | Avelios: "two patients with the same disease feel different" |
| Trust meter visible? | **Optional**, after the end-to-end learning loop works | A numerical trust score is experimental, not an objective assessment |

---

## 1. Architecture

The diagram below is a target, not a prerequisite for the first demo. Trust, mood, the live panel, automated checker, SQLite and SSE are optional until the MUST learning loop in section 2 works. Keep hidden facts out of the learner view. The priorities in section 2 govern all task lists below.

### Target path (prototype voice and tool latency first; use the simplest working path)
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
  → GRADER: evidence-based topic coverage + short feedback and reflection
  → report JSON → feedback screen → SQLite
```

**Important honesty points (say them to judges if asked):**
- The gate limits facts returned by the tool; it does not guarantee appropriate tool calls, prevent invented facts, or prevent reuse of previously retrieved facts. Test these failure modes.
- In voice mode the checker **detects** but can't block, because the audio is already spoken. Blocking only works in text mode or the fallback chain. We report the measured invented-fact rate.
- If implemented, the rater changes trust for the **next** turn. Its classifications are uncertain and are not a validated assessment.
- Log student questions, gate requests/results, and patient statements separately. A returned fact is not proof it was spoken or understood; mark uncertain coverage for review.

### Fallback (if Realtime is too slow, not on our key, or too expensive)
Speech-to-text → backend (gate + LLM + checker that can block) → text-to-speech, using Pipecat + smart-turn for turn-taking. The backend sits in the loop, so the checker can block, but delay goes up. P1 decides with measured numbers.

### Candidate components (implement optional components after the minimum learning loop)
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

**MUST (minimum for both challenges)**
1. English voice in and out, expressive personality, measured turn latency, and interruption/pause handling appropriate to the chosen path.
2. One medically reviewed case with two distinct personas; fixed facts and selective disclosure. Prototype the gate early and retain it only if it works with acceptable latency.
3. A complete juror-usable loop: interview → student conclusion or diagnosis → concise evidence-based feedback → reflection → visible progress. Progress can be a post-session topic summary; distinguish uncertainty.
4. Repeatable checks for disclosure, contradictions and invented facts, including human review of actual transcripts; report counts, sample sizes and latency. No guarantee of zero errors.
5. Working demo, headset, recorded backup, text fallback and README explaining what is real or simulated. Hide unrevealed facts from the learner during the interview.

**SHOULD**
6. Test with 3–5 people and record consented feedback; ask a medical mentor to review the case and debrief.
7. Save sessions, show an evidence-linked topic summary and prepare concise challenge-specific presentations.
8. Automated consistency flagging and bounded simulated-student tests, if time and key budget permit; verify flags against transcripts.

**COULD**
9. Dynamic trust and mood, trust meter, rubric scoring, live notes, cross-session progress, planner, baseline comparison, third persona, exam mode and avatar polish. Treat trust as experimental; avoid penalizing legitimate communication styles.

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
| **13:00** | **Checkpoint 1: one full path** | Speak → patient responds from case → end interview → feedback, reflection and progress shown. If not reached, cut COULD and defer nonessential infrastructure. |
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
1. **Tonight:** test Realtime with a dummy `recall` tool and, if needed, speech-to-text → LLM → text-to-speech. Measure from end of speech to first audio, record sample sizes and key use, and choose a working path early. Expand the sample only within budget.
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
4. Prototype a `recall(topic)` gate and log requests and returned facts; test skipped calls, wrong topics, early disclosure and latency. A gate reduces access to facts, not hallucinations.
5. COULD: trust rules and a behaviour rater. Fixed changes do not make noisy model classifications deterministic or clinically valid. Test conservatively and do not block key facts solely on a score.
6. Realistic reactions to bad questions: jargon → confusion, closed question → short answer, two questions → only one answered.
7. Sat ~11:00: show the case to the Avelios mentors and fix it the same morning.
**Done when:** both personas can discuss the reviewed case, disclose facts appropriately in repeatable tests, and observed failures are recorded honestly.

### P3: Quality, evaluation & data
**Goal:** prove it works beyond one lucky run. This is what sets us apart.
1. **Tonight:** SQLite schema + session saving; one text-mode simulated student talking to the patient engine.
2. Simulated students: thorough, sloppy, rude, adversarial (tries to make the patient invent facts: "and how's your diabetes?"). Smallest model, capped number of runs. **Watch the key budget.**
3. SHOULD: a consistency checker can flag suspected issues for human review. Fact-ID matching alone cannot reliably detect paraphrases, invented details or contradictions.
4. Eval runner `eval/run.py` → `eval/results/<timestamp>.json` + a summary table: leak rate, invented-fact rate, contradictions, delay p50/p95, rude vs. empathetic unlock difference.
5. Minimum debrief: compare recorded questions and patient statements with key case topics; show evidence and uncertainty. An unlock alone is not proof that a topic was asked, spoken or understood. A rubric is optional and requires review.
6. COULD: Langfuse traces, subject to availability and budget.
7. COULD: comparison with a plain chatbot (same case, no gate) → leak rate side by side. A strong slide for both challenges.
**Done when:** a small set of real transcripts has been reviewed for key failure modes, with counts, sample sizes and limitations recorded; automated runs are optional.

### P4: Learning layer, UI & delivery (the list writer)
**Goal:** judges understand it in 10 seconds, and Reply's requirements are covered.
1. **Tonight:** React shell on `MOCK=1` with the scene from the whiteboard sketch: patient, buttons for medical record / help / Diagnose, transcript, live case panel, trust meter.
2. Show session progress without exposing unrevealed case facts. Optional: an instructor-only panel and experimental trust visualization.
3. Robo eyes, simple and charming (CSS/canvas): blink, look away when ashamed, react to mood. **Max 1 hour** looking at avatar alternatives, then decide.
4. MUST end flow: student conclusion → evidence-linked feedback on covered and missed topics → reflection → progress summary. Mark uncertain evidence; do not infer "never asked" or "trust too low" from unlocks alone.
5. MUST: show progress in or after the session without revealing hidden answers. COULD: across-session progress and live notes.
6. **Register the project at 10:00.**
7. Real testers on Saturday afternoon (other hackers, med students if possible): 3–5 sessions, with consented feedback in `docs/testing.md`. Useful validation; the supplied Reply slides do not explicitly require written tester feedback.
8. README + Devpost text, both pitch scripts (Avelios: demo-first, no slides · Reply: 3 minutes, problem → learner → AI role → 2 outcomes → success metric), demo video ×2.
**Done when:** someone who's never seen it understands the screen without explanation, and the end flow works on MOCK and live.

---

## 5. Team rules
- Each person owns their own folders: `voice/` P1 · `engine/` + `contracts/` + `cases/` P2 · `eval/` + `db/` + `grader/` P3 · `web/` P4.
- `main` must always be demoable. Merge every ~2 hours.
- Every LLM call goes through `llm.py` (tracing, cost, model choice in one place). One shared key means we watch spend together.
- Never mock what the judges evaluate: the conversation, the gate and the numbers must be real.
- When behind at a checkpoint: cut COULD first, then SHOULD; protect the complete voice-to-feedback MUST loop for both challenges.

## 6. Still to find out (at the booths, not guesses)
- Avelios: which case/disease, how naturalness is judged, when and how judging "at your table" happens, key cap
- Reply: TUM pitch time + format, whether AWS is required
