# Assessment implementation and release procedure

The post-interview assessor runs three bounded provider calls through llm.py. First it inspects simulation integrity and establishes information availability. Next it scores the full conversation against the released criterion cards. Finally it reviews anchor application and semantic support. A reviewer disagreement withholds all proposed scores. Each pass uses the full transcript. A byte limit rejects oversized requests before sending that pass.

The scoring pass must retain every integrity finding from the first pass. Affected criteria require abstention. Code checks criterion coverage, score/status consistency, exact quotes, speaker ownership and question timing using transcript positions. The review pass checks interpretation and relevance. Automated review can share the same model and therefore share errors.

## Challenge alignment

Avelios_Pitch_HackaTUM.pdf, pages 6–7, describes the feedback-coach direction and product criteria of naturalness, medical consistency, personality and a working live demo. These guide simulation quality. The learner rubric addresses observable history-taking behavior within the station objective.

02_Reply_DeepDive.pdf, pages 7, 9 and 13, presents AI on Campus, a working prototype and project evaluation. Page 13 shows campus competition weights for project, quiz, social participation and treasure hunt. Those weights belong to the competition. Pages 21–27 describe provider and AWS options. The implementation uses the existing configurable OpenAI/OpenRouter wrapper.

## Reviewed research and draft teaching materials

grader/knowledge.py contains a metadata catalog and authored draft criterion cards. Export it for educator review with python -m grader.knowledge. The cards need applicability rules and station-specific anchors before a teacher releases them. The catalog has no fabricated approval or calibration records.

Calgary–Cambridge provides an interview communication framework. The authored cards address opening, clarification and synthesis. The exact hosted edition, locators and rights notes are included in the catalog. [University of Calgary hosted guide](https://cumming.ucalgary.ca/sites/default/files/teams/6/learners%20in%20difficulty/Resources%20for%20PD/The%20Calgary-Cambridge%20Guide%20to%20the%20Medical%20Interview.pdf)

Harvard's published objectives inform the scope of history collection and patient relationships. The station author must translate these broad objectives into assessable, locally calibrated criteria. [Harvard MD Program Objectives](https://medstudenthandbook.hms.harvard.edu/md-program-objectives)

The 2003 study evaluates communication training using standardized patient OSCE ratings across three schools. Its design supports reviewing explicit observable skills across multiple encounters. It supplies no validation of this software. [Yedidia and colleagues](https://jamanetwork.com/journals/jama/fullarticle/197213)

## MeMo decision

MeMo trains a dedicated memory model on synthesized reflection question/answer material, then queries that model through a structured protocol. Its reported evaluations concern general knowledge benchmarks. The current executable knowledge component supplies the approved criterion cards directly in context. No trained MeMo artifact is present. [MeMo v2, sections 4–5](https://arxiv.org/html/2605.15156v2)

A future memory release needs a rights-cleared corpus, corpus fingerprints, source-to-example locators, synthesis prompts and dataset hashes, trained model identity, query protocol and held-out comparison against the criterion-card baseline. Memory answers must carry source provenance, obey a query budget and return an explicit missing-knowledge result. The rubric remains frozen. Enabling memory requires evidence of better grading and preserved abstention behavior. Training or provider evaluation requires the explicit run budget required by the repository.

## Station release and integration

The trusted deployment supplies ASSESSMENT_RELEASE_FILE, a UTF-8 JSON document matching grader.assessment.Release. Print its schema with:

    python -c "from grader.assessment import Release; print(Release.model_json_schema())"

The P2 engine must pin case_version, persona_version and assessment_release_sha256 at session creation. The digest identifies the exact release file bytes. The release contains a named educator approver, calibration record, task, level, symptom, case facts and disclosure rules, persona communication traits, source versions, criterion mappings and assessment prompt. Source records include a locator, rationale, rights record and approval. Only the release owner can attest that these records are authentic.

TODO(medical) P2 and the educator must supply the station's clinical facts and expected history elements from cases/ and personas/. Those directories and contracts/ are absent from the current checkout. The engine stub also omits release pins and transcript_complete. Until those arrive, the existing session endpoint returns an explicit abstention. Grader internal artifacts preserve the existing provisional API. P2 owns the eventual public models.

The engine must set transcript_complete after final speech transcription and logging have completed. Missing or unreliable material must be attested accordingly. The current database has no per-turn quality field. The integrator and P2 must coordinate closure of live turns to prevent transcript changes after the assessment snapshot. Assessment reads the frozen snapshot on retries.

## Reproducibility and operations

Reports record input and prompt hashes, requested model and provider, source mappings, rubric/source/prompt versions, execution stage hashes and automated review results. Restricted database audit records preserve each stage output. llm_calls records the provider-returned model name and token usage. Actual monetary cost requires provider pricing outside the current wrapper.

A database lease prevents two workers from assessing the same session concurrently. It expires after five minutes, exceeding the three 60-second provider timeouts. SDK retries are disabled so retries consume an explicit request. Provider failures return HTTP 503 and preserve the snapshot. An active lease returns HTTP 409. A published result is reused. Old snapshots with a changed protocol abstain to preserve provenance.

The wrapper rejects truncated or filtered completions. Report validation withholds unsupported output. Failure results retain null per-criterion scores. The normal MOCK=1 app remains usable and labels the result as a demo abstention. Existing standalone UI examples remain an explanatory tool with hand-written proposals.

The skeleton has no authentication, institution membership, report ownership, appeals workflow or automated retention enforcement. Multi-user deployment needs integrator-owned authorization and deletion rules for transcripts, snapshots, reports, audit outputs and backups. Each institution must govern provider processing, accessibility, language adaptation and retention before deployment. The assessor remains formative in this implementation. Summative use requires local validation, formal governance and a human appeal process.

## Calibration and verification

Offline checks can run without model calls:

    python -m unittest grader.test_assessment grader.test_mock_interview grader.test_pipeline grader.test_provenance
    python scripts/smoke.py

Export educator labels and actual assessment reports as JSON lists with session_id and criteria. Each criterion contains status and score. Compare them with:

    python -m eval.assessment_metrics --labels labels.json --reports reports.json

The comparison rejects missing/duplicate session-criterion pairs and invalid scores. It reports paired score agreement and error, abstention counts, and ratings issued for evidence educators marked unassessable. It runs no models. No measured clinical agreement exists in this checkout.

Before release, use held-out, de-identified educator-rated interviews across cases, personas, language groups and learner levels. Review citation relevance, inter-rater agreement, missed integrity failures, unfair penalties, abstention and subgroup performance. Agree institution-specific acceptance thresholds before reviewing model results. Re-evaluate after prompt, source, rubric, provider, model or memory changes.
