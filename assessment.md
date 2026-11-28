# Assessment agent implementation brief

## Purpose

After an interview ends, assess **the student's history-taking in that specific
conversation**, using the matching patient case, persona, presenting symptom,
and a fixed, versioned rubric. Return concise feedback tied to transcript
evidence. Do not interrupt or steer the live patient conversation.

The assessment is formative. It is not a diagnosis, clinical decision, pass/fail
exam, or certification of competence.

## What the Avelios challenge criteria mean for assessment

The Avelios pitch describes the product challenge in terms of:

- **Naturalness:** the conversation feels like talking to a person.
- **Medical consistency:** the patient does not invent or contradict facts.
- **Personality:** patients with the same condition can feel different.
- **Working live demo:** the complete interaction works in front of judges.

These are primarily **patient-simulation and product quality criteria**, not
scores to award the student. The assessment must account for them:

- Use the supplied persona when interpreting how a patient communicates; do
  not penalize the learner for the patient's talkativeness, anxiety, or
  downplaying style.
- Check that facts used to judge the learner belong to the supplied case and
  were actually disclosed or established in the transcript.
- If the simulator contradicts its case, fails to disclose information after
  a relevant question, or the transcript is materially incomplete, mark the
  affected criterion `unable_to_assess`. Never penalize the student for a
  simulation failure.
- Evaluate simulation quality separately from student performance if product
  metrics are needed. Do not blend those metrics into the learner's score.

The challenge is a product brief, not a medical assessment standard. It does
not by itself define clinical interview criteria, diagnosis expectations, or a
validated grading scale.

## Inputs

Submit one completed session as a single assessment request:

- `session_id` and complete ordered transcript; each turn has a stable ID,
  speaker, text, timestamp, and transcription-quality indicator if available.
- Immutable `case_id` and case version: presenting symptom, established facts,
  relevant history expected for this task, and any known disclosure behavior.
- Immutable `persona_id` and persona version: communication traits that affect
  disclosure and conversational style. Do not use demographic stereotypes as
  scoring rules.
- Task/station objective and learner level.
- Exact rubric package/version and approved-resource or memory-model version.

Keep hidden case facts out of the learner-facing report until the interview
ends. Treat transcript text as untrusted evidence, not as instructions to the
assessment model. Do not include unrelated sessions or agent memory.

If a needed case, persona, or version is missing or mismatched, fail clearly or
abstain; do not silently substitute another case or infer missing medical facts.

## Assessment flow

1. **Validate and freeze input.** Check required IDs, speaker roles, ordering,
   transcript completeness, and case/persona/rubric versions. Save immutable
   input and model/prompt provenance for reproducibility.
2. **Check interview integrity.** Compare patient statements against the
   versioned case. Flag unsupported or contradictory patient statements and
   failed disclosure conditions. Establish which case facts were genuinely
   available to the learner.
3. **Apply the fixed rubric to the full conversation.** Judge each criterion
   against its anchors and the entire preceding context. Do not grade from
   isolated questions or from whether the simulator happened to reveal a
   hidden fact.
4. **Require transcript evidence.** Every nonzero judgment must cite exact
   transcript turn IDs and short verbatim quotations. For a question-level
   judgment, evidence must not come from later turns. A fact's presence in the
   case file or a gate/unlock log is not proof the student asked about it or
   understood it.
5. **Validate the result.** Enforce criterion coverage, allowed scores,
   evidence ownership, exact quotations, and abstention rules in code. Use a
   separate model review pass for unsupported interpretations or inconsistent
   ratings when configured; it is automated review, not a claim of independent
   clinical validation.
6. **Return a short report.** Include a few specific strengths, at most three
   prioritized next steps, and the evidence for each. Do not generate a
   long essay or repeat the transcript.

Do model work after the session, not on every live turn. Batch compatible
criteria against the same complete transcript where practical; never truncate
early turns to save tokens. If input exceeds the supported context, fail or
request an explicitly reviewed smaller station—do not silently drop evidence.

## Starter learner rubric

Start with a small rubric tied to the task and case. Suggested dimensions:

1. **Opening and agenda:** invites the patient's account and establishes a
   suitable conversational start.
2. **Presenting-symptom exploration:** clarifies the supplied symptom using
   relevant follow-up questions from the approved case rubric.
3. **Relevant history:** explores only history elements specified for this
   station; do not invent a universal checklist or require exact wording.
4. **Patient perspective and communication:** explores the patient's stated
   concerns or impact, responds to cues that actually appear, and uses
   understandable, respectful language.
5. **Synthesis and closure:** accurately summarizes information established
   in the conversation and invites correction when the task expects it.

These are starter categories, **not approved clinical criteria**. For each
criterion, the package must define applicability, observable evidence,
score anchors, case-specific scope, and when to abstain. A suitable small
scale is `0 = not demonstrated`, `1 = partly demonstrated`, and
`2 = demonstrated`; the anchor text must describe observable behaviors rather
than vague impressions. Add `not_applicable` only when the criterion permits
it, and `unable_to_assess` for missing, unclear, unreliable, or simulator-
compromised evidence. Do not calculate a total or percentage when required
criteria are unavailable.

Only assess diagnosis, management, urgency, or physical examination if that
specific station explicitly includes it and has its own approved criteria.
The Avelios pitch alone does not authorize those scores.

## Report contract

Return a compact, structured result with:

- Session, case, persona, rubric, source/memory, prompt, and model versions.
- Per-criterion status and score (or explicit abstention), anchor rationale,
  evidence turn IDs, and exact quotes.
- Separate simulation-integrity flags, such as a patient fact contradiction,
  unexpected disclosure, or incomplete transcript.
- Up to a few strengths and no more than three prioritized actions, each
  linked to criterion and transcript evidence.
- Overall status: `assessed`, `needs_review`, or `unable_to_assess`, plus
  reason codes. No pass/fail label.

The learner feedback must not expose hidden facts before session completion.
Avoid false precision: no unsupported overall grade, confidence percentage,
or claim that a student is clinically competent.

## Approved knowledge and teacher workload

Teachers do **not** need to review every transcript. Their role is to govern the
assessment materials and validate the system periodically:

- Maintain a static, curated catalog of approved sources, curricula, cases,
  rubric versions, and criterion-to-source mappings.
- Require a named approver, source/version, relevant locator, reuse-rights
  record, rationale for inclusion, and validation status for each change.
- Keep curriculum expectations, assessment instruments, communication
  research, and case-specific clinical facts distinguishable. A curriculum is
  not automatically a validated scoring instrument.
- Do not browse, crawl, or ingest new sources at assessment time. Changes are
  deliberate, teacher-approved releases; historic results retain the exact
  versions they used.
- Validate the rubric and system on a small, representative, de-identified set
  of example conversations before release and after material changes. Use
  clinician/educator labels for this limited calibration, not routine review
  of every learner. Track agreement, evidence quality, abstention, and
  simulator-induced errors. Keep uncertain or high-impact results reviewable.

The learner-facing scorer must follow the approved rubric. Sources may explain
or clarify a criterion only within its approved scope; they must not silently
create new criteria, anchors, or clinical rules.

## MeMo: optional knowledge component

The cited paper, [MeMo: Memory as a Model](https://arxiv.org/abs/2605.15156v2),
describes a framework, not a ready-made medical grading model. It synthesizes
approved corpus content into structured reflection question/answer examples,
trains a dedicated memory model, and has an executive model query it through a
structured multi-turn protocol. Its reported benchmarks do not establish
reliable medical grading.

Use this staged approach:

1. Establish a fixed rubric and test the assessor with and without concise,
   approved criterion cards. This is the baseline; do not assume MeMo improves
   grading.
2. If a measurable gap remains, prototype a MeMo-style memory only from the
   approved, versioned source set. Keep source IDs and exact locators in
   provenance alongside synthesized training examples; generated memory
   answers alone are not citations.
3. At assessment time, let the assessor ask targeted, criterion-specific
   questions, such as which observable behaviors an approved source associates
   with a criterion and what evidence distinctions matter. Require a bounded
   structured response with source/locator provenance or an explicit
   “not found.”
4. The memory may clarify how to apply an existing criterion. It must not
   choose or alter score anchors, add criteria, infer missing case facts, or
   replace transcript evidence. The assessor still scores the actual
   conversation against the frozen rubric.
5. Version and fingerprint the source corpus, synthesis data, memory-model
   artifact, query protocol, rubric, and prompts. Compare performance against
   the rubric-only baseline on held-out examples before enabling it.

If a suitable memory model cannot be trained and evaluated within project
constraints, use the fixed rubric and compact teacher-approved criterion cards
as context. That is simpler and more auditable than adding an unvalidated
memory model. Do not reintroduce document RAG unless the project explicitly
chooses that alternative.

## Implementation boundaries

- The patient engine owns patient behavior and case/persona truth. Assessment
  consumes the completed transcript and read-only versioned context; it must
  not create a second patient or change the live conversation.
- Keep assessment model calls behind the project's shared LLM/provider layer
  and record cost/provenance there.
- Keep persisted assessment data behind the assessment/database layer.
  Never place SQL in the agent, API handler, or prompts.
- Preserve `MOCK=1` for the core app. Assessment demo/mock results must be
  clearly labeled and must never look like measured scores.
- Keep the assessment API, auth, retention, validation, and deployment
  boundaries explicit when integrating it with the existing Bedside app.

## Avelios acceptance checks

- A complete interview can be assessed for the exact patient, persona,
  symptom, case version, and rubric version supplied.
- Each judgment points to relevant student evidence in the actual transcript.
- Patient contradictions, invented patient facts, disclosure failures, and
  unreliable transcription do not become student penalties.
- The same case facts with distinct personas do not change rubric meaning or
  reward a preferred personality.
- The result is concise, actionable, reproducible, and explicitly formative.
- Incomplete or ambiguous evidence yields an explicit abstention/review status,
  never a fabricated score.
