# Offline patient-behavior review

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
