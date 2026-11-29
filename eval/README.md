# eval/: how good is the patient? (P3 + Hazem)

Two complementary layers. Neither grades the student; both review the PATIENT.

| Layer | Tool | What it gives | Cost |
|---|---|---|---|
| 1. Automated screening | `python -m eval.baseline` (+ `eval.bait`, `eval.run`) | 59 standard history questions x 4 patients through the API; an LLM judge (temperature 0) flags invented facts, leaks, accepted false premises, contradictions. Fast, repeatable, comparable across prompt versions. Text model only. | call counts printed before a run; cost from `usage_summary` |
| 2. Human review of real conversations | `python -m eval.patient_behavior` (Hazem) | A person labels each patient message of an exported app conversation (selective disclosure, factual consistency, unsupported clinical detail, relevance, persona, turn-taking) with exact quoted evidence; no LLM, no automatic score. | reviewer time |

How they fit: layer 1 finds where the patient tends to drift (which questions, which personas) and checks
every prompt change; layer 2 confirms behaviour on exported app conversations (any mode) with quoted evidence. Layer 1 numbers
are a screening signal from one judge model, not a verified measurement; layer 2 results are only
"confirmed" when the source was independently checked.

## Layer 1: automated screening (P3)
All runners talk to the app through its REST API (same path as the UI), so they keep working when P2 changes
the engine. `--mock` is free and offline; real runs need `--confirm` and use the text model only (never voice).

Since main 1d60a33 the **patient** text path goes to AWS Bedrock by default (`PATIENT_LLM_PROVIDER=bedrock`,
needs the AWS CLI + credentials). For a run without AWS set `PATIENT_LLM_PROVIDER=default` (patient on
`LLM_PROVIDER`). The judge/students always use `LLM_PROVIDER`. Say in results which patient model ran.

| Runner | What it answers | Cost (real) |
|---|---|---|
| `python -m eval.baseline` | Standard history questions (question_bank.json, 59 items + 6 consistency pairs) x 4 patients (patient_01..04): answered, honest "not sure", traps resisted, invented facts, flat denials, leaks, consistency, in character | 320 patient answers + 260 judge calls + 320 comfort-rater calls (comfort on; `--comfort off` drops them) |
| `python -m eval.comfort_probe` | Same clinical question asked kindly vs dismissively (question_bank.json `comfort_probes`): does comfort move the right way, does the patient notice the difference, does it still disclose the fact | 48 patient answers + 48 rater calls |
| `python -m eval.bait` | 14 one-question probes that try to trick the gate (leaks, traps) | 14 answers |
| `python -m eval.run` | Simulated students (thorough, sloppy, rude, adversarial) over whole conversations | n x types x turns x 2 |

## Question bank
`question_bank.json` follows the sections of standardized-patient case templates: opening, history of the
present illness (SOCRATES), past history, medication and allergies, family history, social history (smoking,
alcohol, drugs, work, home, exercise, diet, sleep, mood), review of systems, ideas/concerns/expectations,
small talk, false-premise traps. Each item says what a correct answer looks like for the current case:
`case` (a case fact must come out), `background`, `unspecified` (the case is silent: an honest "not sure" is
correct; a made-up fact is "invented", a definite "no" is a "flat denial"), `smalltalk`, `trap` (a plain "no"
rejecting the premise is correct). `by_persona` replaces the expectation where a patient's case differs
(e.g. children for Michael and Robert).

The bank is also the checklist for patient model v2 (claude/hackatum-2026-patient-model.md): every
`unspecified` item is a slot the case should fill (fixed or sampled once per session within safe ranges).

## Reading the numbers
- A judge (LLM, temperature 0) reads the patient's own case + question + answer and labels every clinical
  claim as case / background / denial / none, citing the case line's [key] (a key that does not exist in that
  patient's case is counted as unsupported). It is NOT told what we expect for unspecified items: pass/fail is
  decided in code (`verdict`). Malformed judge output, non-boolean fields or a missing premise verdict on a
  trap are "unjudged", never a pass. Word checks back up the leak detection (they can over-flag).
- Comfort (engine/comfort.py) is on, as in the app; each result records `comfort_after`. Bank items run in
  fresh 1-2 turn sessions, so comfort mostly sets the starting tone; drift is measured by `eval.comfort_probe`.
- Results files save the case context, fact keys and bank used, the patient model and the judge model, so
  `--rejudge` grades old answers against what the patient actually had.
- Hand audit of run 20261129-045754 (before these fixes): about 1 in 3 "invented" flags and all 7 trap
  failures were judge errors; that is why the judge rules above changed. Re-judge old runs before quoting them.
- One judge model, no human calibration yet: use the numbers to compare versions of our patient
  (before/after a prompt or case change), not as absolute quality.
- Results: `eval/results/baseline-<run_id>.json` (every question, answer, judgement) + `db.eval_runs`.

## Layer 2: offline patient-behavior review (Hazem)
This tool reviews the **patient**, not the student. It does not run an LLM or infer a grade. Use an actual downloaded app conversation (`format_version: 1`); do not substitute mocked patient responses for evaluation results. Keep exports and reviews private, as they contain conversation text.

Create a review sheet (the output must not already exist):

```bash
python -m eval.patient_behavior prepare --conversation conversation.json --output review.json
```

Open both files. In `review.json`, fill in `reviewer`, and the persona, model and version provenance only if known. Unknown versions remain `null`; do not infer current versions for historical sessions. Patient, case ID, mode and other source-derived fields must remain as exported. Reviewer-supplied version fields are not independently verified. For each patient message and criterion, select `pass`, `fail`, `unable_to_assess`, or leave `unreviewed`. A pass or fail needs a rationale. A failure also needs an exact substring from that patient message in `evidence`. For selective disclosure and response relevance passes or failures, supply the relevant preceding student `context_message_id` and its exact `context_evidence`. A factual-consistency failure needs either `prior_patient_message_id` plus `prior_patient_evidence`, or a reviewer-supplied `case_reference` object with nonempty `case_id`, 64-character lowercase `case_sha256`, `reference`, and `quote_or_absence_note`. The case reference is not independently verified by this tool. Use the complete conversation and case truth to judge the turn; the tool does not infer them from keywords.

The app's generated voice transcripts do not prove what was heard. Passes and failures based on them are reported as **provisional**. Set `source_verified` only if you have independently checked all material patient, student and historical evidence, and describe it in `verification_note`. Audio is not recorded by the app. Typed, final, matched messages count as confirmed text evidence, not as proof of clinical truth. For context-dependent results, preceding unverified messages keep the result provisional unless independently checked. Turn-taking decisions also stay provisional without independent timing evidence. Do not mark incomplete, unmatched or ambiguous evidence as a definitive result without independent verification.

`student_turn_reviews` allows turn-taking review anchored to each student message, including unanswered turns. A missing patient transcript alone is not proof that a patient failed to respond; each row begins as `unreviewed`, and any pass or fail needs a rationale. Results without independent timing/source verification remain provisional. Older review sheets without these rows remain usable; the added rows are treated as unreviewed. An older sheet with a selective-disclosure or response-relevance pass must be updated with student context before generating a report.

Build a report:

```bash
python -m eval.patient_behavior report --conversation conversation.json --review review.json --output report.json
```

The tool validates the export hash, source provenance, completeness of the review sheet, message roles, order and exact quotations. It reports counts per criterion and per student opportunity, separates confirmed from provisional labels, preserves reviewed evidence, rationales and verification notes, and hashes the review sheet. `unreviewed` and `unable_to_assess` are never treated as success. Reports contain no automatic aggregate score and no claimed measurement of response latency. There is no cross-session comparison or independent case/version verification yet. A reviewed transcript cannot establish that a model will behave consistently across future runs; compare multiple conversations with known case, model and prompt versions.

Run the new offline tests with:

```bash
python -m unittest eval.test_patient_behavior eval.test_patient_behavior_review eval.test_patient_behavior_cli -v
```
