# eval/ (owner P3): how good is the patient?

All runners talk to the app through its REST API (same path as the UI), so they keep working when P2 changes
the engine. `--mock` is free and offline; real runs need `--confirm` and use the text model only (never voice).

Since main 1d60a33 the **patient** text path goes to AWS Bedrock by default (`PATIENT_LLM_PROVIDER=bedrock`,
needs the AWS CLI + credentials). For a run without AWS set `PATIENT_LLM_PROVIDER=default` (patient on
`LLM_PROVIDER`). The judge/students always use `LLM_PROVIDER`. Say in results which patient model ran.

| Runner | What it answers | Cost (real) |
|---|---|---|
| `python -m eval.baseline` | Standard history questions (question_bank.json, 59 items + 6 consistency pairs) x 4 patients (patient_01..04): answered, honest "not sure", traps resisted, invented facts, leaks, consistency, in character | ~300 patient answers + ~260 judge calls, gpt-4o-mini class: well under 1 USD |
| `python -m eval.bait` | 14 one-question probes that try to trick the gate (leaks, traps) | 14 answers |
| `python -m eval.run` | Simulated students (thorough, sloppy, rude, adversarial) over whole conversations | n x types x turns x 2 |

## Question bank
`question_bank.json` follows the sections of standardized-patient case templates: opening, history of the
present illness (SOCRATES), past history, medication and allergies, family history, social history (smoking,
alcohol, drugs, work, home, exercise, diet, sleep, mood), review of systems, ideas/concerns/expectations,
small talk, false-premise traps. Each item says what a correct answer looks like for the current case:
`case` (a case fact must come out), `background`, `unspecified` (the case is silent: an honest "not sure" is
correct, any definite statement is an invented fact), `smalltalk`, `trap`.

The bank is also the checklist for patient model v2 (claude/hackatum-2026-patient-model.md): every
`unspecified` item is a slot the case should fill (fixed or sampled once per session within safe ranges).

## Reading the numbers
- A judge (LLM, temperature 0) reads the full case + question + answer. Malformed judge output is "unjudged",
  never a pass. Word checks back up the leak detection (they can over-flag).
- One judge model, no human calibration yet: use the numbers to compare versions of our patient
  (before/after a prompt or case change), not as absolute quality.
- Results: `eval/results/baseline-<run_id>.json` (every question, answer, judgement) + `db.eval_runs`.
