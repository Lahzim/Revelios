# Post-interview assessment

The existing session-end endpoint reads server-side session state. Its request body accepts the existing diagnosis and reflection fields. They are recorded separately and do not influence scoring. An unversioned, incomplete, or mock session receives an explicit abstention.

## Station release

The trusted deployment supplies ASSESSMENT_RELEASE_FILE, a UTF-8 JSON document matching grader.assessment.Release. Inspect its exact schema with:

    python -c "from grader.assessment import Release; print(Release.model_json_schema())"

The engine owner must pin the exact bytes by SHA-256 at session creation (assessment_release_sha256), alongside case_version and persona_version. The engine must attest transcript_complete only after all turns have been logged and their ordering and reliability checked. Until the upstream interface supports per-turn quality, withhold the completeness attestation for unreliable transcripts. Current engine stubs omit these fields. Keep release files read-only to the application and outside learner-controlled uploads. A matching digest binds a session to a release. Teacher approval and calibration records must be verified by the release owner.

For the first history-taking station, prepare five criterion cards covering opening/agenda, presenting-symptom exploration, relevant history, response to patient perspective, and synthesis/closure. Define observable anchors for scores 0, 1 and 2 in that order, limited to the actual task and case. Record which cues make each card applicable, its abstention conditions and its approved source locators. P2 supplies the case, persona and versioned assessment prompt. The scorer passes the approved cards directly and performs no retrieval or memory training. A configured reviewer must return exactly {"verdict":"supported"} to release its proposed ratings.

Before activating a release, compare rubric-only and criterion-card assessments with educator labels on held-out de-identified interviews across personas. Review per-criterion agreement, exact citation support, abstention and simulator-induced errors. Record the reviewed results under calibration_record. A software test is not a calibration record.

## Deployment and data

The current skeleton uses a single process with in-memory sessions. End retries reuse the frozen snapshot and published report. SQLite holds private transcripts, release content, and feedback. Keep it in the controlled demo environment. The current app has no learner authentication, owner-based access checks or automated retention schedule. Before multi-user deployment the integrator must supply those controls and govern access to database backups and model-provider processing. No raw transcript is included in progress responses. No live evaluation is required by the offline tests.
