# Assessment implementation and release procedure

## Local assessment lab

Start the backend with python -m uvicorn app.main:app --host 127.0.0.1 --port 8000. In web/, run npm ci once and npm run dev -- --host 127.0.0.1. Open http://127.0.0.1:5173. The Vite development proxy forwards /api requests to the existing backend.

The lab loads David's supplied transcript and offers JSON upload, profile selection and an editable input. Preview assessment input freezes the transcript, persona, rubric and selected source summaries without making model calls. Sources shows the exact authored summaries and their locators, versions and scope limits. Rubric shows all score anchors and abstention rules. Persona shows the full supplied patient context.

If running is disabled, the message beside the run button explains whether provider setup or a fresh preview is needed. Configure OPENAI_API_KEY in the local, git-ignored .env file, or choose LLM_PROVIDER=openrouter with OPENROUTER_API_KEY. Reload .env settings refreshes only the shared text-provider settings and resets the cached SDK client. Provider or model changes require a new preview. Keys stay on the backend. Ordinary UI requests time out after 15 seconds and assessment requests after 195 seconds, with an explicit recovery message.

Run assessment explicitly requests one assessment with up to three provider calls. It uses the backend's existing .env provider configuration. The page disables running when credentials are unavailable and labels MOCK=1 clearly. The run uses the frozen preview and checks its fingerprint. Repeating the same run ID returns its existing result. Preview again to intentionally start another assessment. Check result retrieves an existing result after a browser request failure.

Exact model inputs displays the stored system and user messages for each attempted integrity, grading and review call, together with its returned output. Each stage adds its own output schema and, where applicable, preceding integrity findings and proposed ratings. These messages document what was sent to the model. The linked papers remain external documents. The runtime consumes the embedded summaries. Failed provider attempts retain the attempted messages and error type, without storing exception text or credentials.

The report shows criterion scores or abstentions, next steps, and clickable transcript quotations. Download inspection JSON exports the frozen input, report and stage trace. The /assessment-lab endpoints accept only loopback clients. Uploaded inputs and full model requests are stored in SQLite under the same retention and access requirements as transcripts. This developer inspection interface exposes private context and should stay local. Existing databases receive the request_json audit column during init_db().

assessment.md preserves the original implementation brief. The automatic workflow below reflects the subsequent decision to assess conversations without per-session human approval. Institution-approved station releases remain an optional workflow.

## Automatic transcript assessment

The default unpinned transcript workflow now assesses observable conversation behavior directly against the versioned educational resources. It requires no educator approval file or per-conversation human review. Its rubric is explicitly source-backed and uncalibrated. Existing pinned case releases remain supported. An invalid or mismatched pinned case release continues to fail clearly.

The general profile covers opening, clarification, patient perspective, clear language and synthesis. It receives the full supplied persona_context, including disclosure and language behavior. A source symptom list supplies potential inquiry topics. Patient-specific facts remain established only by the transcript or a matching case. Without case truth the report labels case consistency as unverified.

Prepare David's supplied transcript using its selected chest-discomfort profile without any model calls:

    python -m grader.conversation --input fixtures/david_miller_interview.json --output prepared-interview.json --prepare-only

Run one actual assessment through the configured provider with:

    python -m grader.conversation --input fixtures/david_miller_interview.json --output assessment-report.json --confirm --runs 1

This uses three bounded calls, covering integrity, scoring and automated review. The confirmation flag authorizes provider spending for a manual command-line run. Runtime session assessment proceeds automatically. Output filenames must be new. Provider credentials and model settings come from the existing .env configuration. MOCK=1 produces an explicit abstention.

The optional suspected_heart_attack profile adds sourced inquiry criteria for chest discomfort, spread of discomfort, breathlessness, associated features and supported tentative reasoning. Select it explicitly with --profile suspected_heart_attack. The general mode keeps its general communication scope. The profile selector is a learning target and establishes no patient diagnosis. [NHLBI symptoms](https://www.nhlbi.nih.gov/health/heart-attack/symptoms), [AHA warning signs](https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack), [NHS symptoms and diagnosis](https://www.nhs.uk/conditions/heart-attack/)

David's supplied transcript now selects chest_discomfort. It adds six history criteria covering symptom description, timing, spread, triggers and relief, associated features and relevant cardiovascular history. The source is NICE CG95 recommendation 1.3.2.1. Its stable-chest-pain section informs the history elements, with explicit limits against classifying David's uncharacterized presentation as stable or assigning a cardiac diagnosis. The persona continues to inform communication assessment. The CLI honors assessment_profile from the input unless --profile explicitly overrides it. [NICE clinical assessment](https://www.nice.org.uk/guidance/cg95/chapter/recommendations)

Clinical reference summaries, version dates and exact section locators are stored in grader/conversation.py and embedded in each prepared input. This first profile contains authored extraction from these sources. Adding other conditions requires a separately versioned, source-backed profile. Assessment uses the frozen resource context locally.

Diagnostic statements have their own evidence records. A supported hypothesis requires earlier student inquiry, earlier patient information and source references. Full reasoning credit requires such a supported hypothesis. The code rejects later evidence and a disease label with no supporting record. Automated review checks whether those earlier turns actually support the interpretation. Diagnosis correctness remains unavailable without patient truth and the necessary diagnostic evidence.

Conversation-only integrity has a separate output schema. Its available_fact_indices field permits only an empty list, and transcript references belong in evidence.turn_id. This mode permits transcript contradictions, incomplete speech and unreliable transcription flags. Quoted admissions of missing information are recorded separately, preserving credit for appropriate student inquiry. Case-specific unsupported facts and disclosure failures require case truth. Validation failures retain the stage and field-level issue codes, and the lab presents them as a processing failure with no student rating.

Unknown timestamps exclude timing judgments without blocking verbal assessment. Unknown interview completeness allows evidence of observed behavior and withholds zero scores based on absence. Interrupted or unverified speech remains visible to integrity checking. Missing case truth limits simulator-consistency checks. These limitations appear in the report scope and criterion abstentions.

The educator-approved compilation workflow below remains available for institutions that choose locally governed station rubrics. It is an optional release path.

The post-interview assessor runs three bounded provider calls through llm.py. First it inspects simulation integrity and establishes information availability. Next it scores the full conversation against the released criterion cards. Finally it reviews anchor application and semantic support. A reviewer disagreement withholds all proposed scores. Each pass uses the full transcript. A byte limit rejects oversized requests before sending that pass.

The scoring pass must retain every integrity finding from the first pass. Affected criteria require abstention. Code checks criterion coverage, score/status consistency, exact quotes, speaker ownership and question timing using transcript positions. The review pass checks interpretation and relevance. Automated review can share the same model and therefore share errors.

## Challenge alignment

Avelios_Pitch_HackaTUM.pdf, pages 6–7, describes the feedback-coach direction and product criteria of naturalness, medical consistency, personality and a working live demo. These guide simulation quality. The learner rubric addresses observable history-taking behavior within the station objective.

02_Reply_DeepDive.pdf, pages 16–19, asks for a real university learning, teaching or assessment problem and a complete learning experience including practice, feedback, reflection and progress. Its project criteria assign 40% to creativity and innovation and 20% each to impact, technical execution and presentation. Pages 21–27 describe provider and AWS options. The implementation uses the existing configurable OpenAI/OpenRouter wrapper.

## Reviewed research and draft teaching materials

grader/resource_catalog.py stores eight educational source records and authored draft criterion cards. grader/knowledge.py validates and compiles selected approved summaries into a station release. The catalog records source versions, locators, scope limits, reuse notes and the verification date. Its fingerprints cover the stored authored records. The linked original documents can change independently. Full articles and PDFs are accessed through their source links.

| Resource | Intended use |
| --- | --- |
| [Calgary-Cambridge guide](https://cumming.ucalgary.ca/sites/default/files/teams/6/learners%20in%20difficulty/Resources%20for%20PD/The%20Calgary-Cambridge%20Guide%20to%20the%20Medical%20Interview.pdf) | Opening, clarification and synthesis |
| [Harvard MD objectives](https://medstudenthandbook.hms.harvard.edu/md-program-objectives) | Curriculum alignment for history and patient relationships |
| [GMC graduate outcomes](https://www.gmc-uk.org/cdn/documents/outcomes-for-graduates-2020_pdf-84622587.pdf) | Graduate expectations, adapted to local level |
| [UK communication curriculum consensus](https://www.ukccc.org.uk/wp-content/uploads/2013/10/UKC-consensus-statement-comms-curricula-Med-Ed-Oct-08.pdf) | Context, diversity and access needs |
| [Yedidia and colleagues, 2003](https://jamanetwork.com/journals/jama/fullarticle/197213) | Calibration design across encounters |
| [Burt and colleagues, GCRS, 2014](https://bmjopen.bmj.com/content/4/3/e004339) | Rater reliability, bias and drift review |
| [Brown and colleagues, 2021](https://www.mededportal.org/doi/full/10.15766/mep_2374-8265.11160) | Conditional guidance for selected sensitive-topic communication |
| [AHRQ clear communication](https://www.ahrq.gov/health-literacy/improve/precautions/tool4.html) | Understandable spoken language within station scope |

The Yedidia and GCRS studies inform calibration. The compiler rejects their use as sources of learner scoring requirements. Brown's communication material applies only within an educator-selected sensitive-topic station. Clinical content still comes from P2's case and persona artifacts. MeMo remains an architectural reference in the section below.

Export the review catalog and approval field schema with:

    python -m grader.knowledge catalog --output resource-review.json

The exported draft cards match the internal Card schema. Educators select applicable cards and adapt anchors to the learner level and station objective. The history card contains TODO(medical) until P2 and the educator specify its scope. Existing approval records continue to govern the station rubric and calibration.

For each selected source ID, an educator records an approval in a JSON object keyed by that ID. Each approval has resource_sha256 from the export, approver, approved_on in YYYY-MM-DD form, rights_record and rationale. The rights_record identifies the reviewed use and applicable terms. The approval author attests to their authority. These records require the deployment owner's access controls.

Compile these approvals into the existing, approved station release with:

    python -m grader.knowledge compile --release station.json --approvals approvals.json --output station-with-resources.json

This command uses the source_ids already selected in each criterion. It preserves the criteria, anchors, task, case and persona. It embeds the relevant authored summaries and approvals, replaces matching source provenance records, and sets source_version to the catalog version. Both output commands require a fresh filename to preserve versioned review artifacts. The compiler rejects stale approval hashes, unresolved medical placeholders and calibration-only scoring sources. Arbitrary case-specific sources remain supported by the existing release schema.

Point ASSESSMENT_RELEASE_FILE at the compiled file and have the engine pin its exact byte hash at session creation. The normal capture function freezes its resource pack with the transcript. All three assessment passes receive the embedded summaries and scope limits. Runtime assessment reads the pinned release locally. Historic releases retain their own embedded resources across catalog changes. Reports include the pack version, pack hash and per-criterion source URLs and record hashes. Legacy releases continue to support their existing source records.

Calgary–Cambridge provides an interview communication framework. The authored cards address opening, clarification and synthesis. The exact hosted edition, locators and rights notes are included in the catalog. [University of Calgary hosted guide](https://cumming.ucalgary.ca/sites/default/files/teams/6/learners%20in%20difficulty/Resources%20for%20PD/The%20Calgary-Cambridge%20Guide%20to%20the%20Medical%20Interview.pdf)

Harvard's published objectives inform the scope of history collection and patient relationships. The station author must translate these broad objectives into assessable, locally calibrated criteria. [Harvard MD Program Objectives](https://medstudenthandbook.hms.harvard.edu/md-program-objectives)

The 2003 study evaluates communication training using standardized patient OSCE ratings across three schools. Its design supports reviewing explicit observable skills across multiple encounters. It supplies no validation of this software. [Yedidia and colleagues](https://jamanetwork.com/journals/jama/fullarticle/197213)

## MeMo decision

MeMo trains a dedicated memory model on synthesized reflection question/answer material, then queries that model through a structured protocol. Its reported evaluations concern general knowledge benchmarks. The current executable knowledge component supplies the approved criterion cards directly in context. No trained MeMo artifact is present. [MeMo v2, sections 4–5](https://arxiv.org/html/2605.15156v2)

A future memory release needs a rights-cleared corpus, corpus fingerprints, source-to-example locators, synthesis prompts and dataset hashes, trained model identity, query protocol and held-out comparison against the criterion-card baseline. Memory answers must carry source provenance, obey a query budget and return an explicit missing-knowledge result. The rubric remains frozen. Enabling memory requires evidence of better grading and preserved abstention behavior. Training or provider evaluation requires the explicit run budget required by the repository.

## Optional institution-governed station release

The trusted deployment supplies ASSESSMENT_RELEASE_FILE, a UTF-8 JSON document matching grader.assessment.Release. Print its schema with:

    python -c "from grader.assessment import Release; print(Release.model_json_schema())"

The P2 engine must pin case_version, persona_version and assessment_release_sha256 at session creation. The digest identifies the exact release file bytes. The release contains a named educator approver, calibration record, task, level, symptom, case facts and disclosure rules, persona communication traits, source versions, criterion mappings and assessment prompt. Source records include a locator, rationale, rights record and approval. Only the release owner can attest that these records are authentic.

TODO(medical) P2 supplies case-specific clinical facts and expected history elements from cases/ and personas/. Those directories and contracts/ are absent from the current checkout. The engine stub also omits release pins and transcript_complete. These fields enable case-specific integrity checks. Unpinned non-mock sessions use automatic conversation assessment with case consistency labeled unverified. Grader internal artifacts preserve the existing provisional API. P2 owns the eventual public models.

The engine must set transcript_complete after final speech transcription and logging have completed. Missing or unreliable material must be attested accordingly. The current database has no per-turn quality field. The integrator and P2 must coordinate closure of live turns to prevent transcript changes after the assessment snapshot. Assessment reads the frozen snapshot on retries.

## Reproducibility and operations

Reports record input and prompt hashes, requested model and provider, source mappings, rubric/source/prompt versions, execution stage hashes and automated review results. Restricted database audit records preserve each stage output. llm_calls records the provider-returned model name and token usage. Actual monetary cost requires provider pricing outside the current wrapper.

A database lease prevents two workers from assessing the same session concurrently. It lasts 1050 seconds, exceeding the three five-minute assessment request limits. SDK retries are disabled so retries consume an explicit request. Provider failures return HTTP 503 and preserve the snapshot. An active lease returns HTTP 409. A published result is reused. Old snapshots with a changed protocol abstain to preserve provenance.

The wrapper rejects truncated or filtered completions. Report validation withholds unsupported output. Failure results retain null per-criterion scores. The normal MOCK=1 app remains usable and labels the result as a demo abstention. Existing standalone UI examples remain an explanatory tool with hand-written proposals.

The skeleton has no authentication, institution membership, report ownership, appeals workflow or automated retention enforcement. Multi-user deployment needs integrator-owned authorization and deletion rules for transcripts, snapshots, reports, audit outputs and backups. Each institution must govern provider processing, accessibility, language adaptation and retention before deployment. The assessor remains formative in this implementation. Summative use requires local validation, formal governance and a human appeal process.

## Calibration and verification

### Evidence review and practice UI

Run the repository backend with python -m uvicorn app.main:app --host 127.0.0.1 --port 8010, then open http://127.0.0.1:8010/coach. The UI is served directly by the grader router from web/coach.html, coach.css and coach.js. It uses the existing backend and needs no frontend package installation. The earlier standalone example viewer remains available through python -m web.assessment_demo.

Open a completed session ID to review criterion observations, exact transcript citations, source locators and simulation integrity flags. Clicking a quotation highlights its turn. The view exposes the frozen completed transcript and approved rubric descriptions. Case truth and hidden persona context stay in the assessment input. An unfinished session returns HTTP 409 before its debrief is exposed. Historical reports without validated evidence show unavailable scores.

Learners can save a reflection after reviewing their interview. Reflections are persisted separately from the immutable assessment. Selecting another completed session compares the chosen criterion only when case, persona, approved materials, provider, model and policy agree. Both attempts need reliable criterion evidence. The result describes a higher, equal or lower ordinal anchor in the observed attempts. It supplies both rationales and quotations. A missing or compromised rating yields an unavailable comparison.

The text interview controls are connected to the existing /sessions and /text_turn endpoints. Starting a real interview and restoring a moment are disabled in the current checkout because engine/core.py is still an integrator stub. The coach/config endpoint explains this state. P2's state restoration and approved station interface require coordination before enabling live retries. The retry target service already validates a cited student question and identifies its preceding transcript prefix. A real retry must restore P2's patient state from that point, preserve case/persona and release versions, and keep the original transcript immutable. Replaying canned patient replies cannot supply that integration.

The existing app lacks authentication. Keep the coach bound to loopback for local development. Reflection storage shares the transcript's retention requirements. Checks for the evidence view, comparisons and completed-session visibility run with python -m unittest grader.test_coaching.

Offline checks can run without model calls:

    python -m unittest discover -s grader -p "test_*.py"
    python scripts/smoke.py

Export educator labels and actual assessment reports as JSON lists with session_id and criteria. Each criterion contains status and score. Compare them with:

    python -m eval.assessment_metrics --labels labels.json --reports reports.json

The comparison rejects missing/duplicate session-criterion pairs and invalid scores. It reports paired score agreement and error, abstention counts, and ratings issued for evidence educators marked unassessable. It runs no models. No measured clinical agreement exists in this checkout.

Before release, use held-out, de-identified educator-rated interviews across cases, personas, language groups and learner levels. Review citation relevance, inter-rater agreement, missed integrity failures, unfair penalties, abstention and subgroup performance. Agree institution-specific acceptance thresholds before reviewing model results. Re-evaluate after prompt, source, rubric, provider, model or memory changes.

### Live verification on David's excerpt

Conversation integrity has its own schema: without case truth, case-fact indices must be empty and missing patient information is recorded separately from disclosure failures. Every stage explicitly requests JSON. Provider failures and response-validation failures include their stage and safe diagnostics in the report and lab UI.

In conversation mode, invalid criterion proposals are withheld individually and unsupported feedback is omitted before automated review. These adjustments are audited. Exact quotation, question-reference, integrity and completeness checks remain enforced. A reviewer may propose corrected ratings using the same schema and validation; a rejected review still withholds all grades. This requires no human approval in the runtime flow.

The explicitly budgeted live check reached integrity and grading, then rejected an uncited action and invalid evidence references. The two saved provider outputs were reused only after verifying exact request fingerprints, and the remaining approved call performed review. No replacement inference was substituted. The resulting run, `lab-73c907228d3240d8af6aef92802b83a2`, returned `needs_review` with no student grades: the reviewer rejected the assessment. Its proposed correction also described an ordinary smoking question as jargon. This is evidence of a remaining grading-quality problem, not a successful scoring validation. The lab exposes the exact requests, responses, withheld proposals and rejection reason. This single excerpt establishes neither reliability nor clinical validity.

### Weighted percentage grades

The user-selected aggregation policy `bedside-weighted-closure-60-v1` assigns 60% to synthesis/closure, 15% to communication and 25% to history-taking. The `synthesis` criterion supplies the closure section. Communication includes opening, clarification, patient perspective, accessible language and patient choice when present. History uses the selected profile's history criteria. Clinical reasoning remains additional feedback and does not contribute to the closure weight. An unknown criterion blocks the total until explicitly mapped.

Each applicable 0–2 criterion is weighted equally inside its section. Section percentage = earned points / possible points × 100. Final percentage = closure × 0.60 + communication × 0.15 + history × 0.25. Calculation uses rational arithmetic and rounds half up only for display. A supported zero displays as 0%; null means unavailable. There are no pass/fail bands.

New session captures and lab previews freeze section membership, weights and policy version in `grading_policy`; reports include the resulting `grading` summary. The backend rechecks the input fingerprint, rubric, exact evidence, completion and automated review before publishing totals. Valid N/A criteria are excluded within sections. Missing or entirely inapplicable sections never redistribute their weights. In particular, the general communication-only profile cannot produce this three-section final grade. Unknown completeness, required unavailable criteria and unresolved integrity flags withhold the final grade. Unaffected supported sections remain inspectable. Historic reports without the matching policy are preserved and receive no retroactive weighted grades.

The React lab and `/coach` show weighted section cards, criterion percentage deep dives, evidence links, sources, and the final percentage after the feedback. The local developer lab retains raw inspection tools separately. The percentage display follows the agreed designer brief. Scoring tests and browser checks use labelled offline test artifacts, make no model calls and establish arithmetic/UI behavior only; they do not resolve the live-grader quality limitations above.

### Full assessment verification: 28 November 2026

Offline result: **77 tests passed**, plus 14 subtests. The frontend production build, Python lint, mock end-to-end smoke check and JavaScript transcript-event regression checks passed. The two newly authored scoring fixtures now clear their question reference when removing its evidence, with explicit user approval; assertions and production validation were preserved.

Browser checks exercised David's preview, five chest-profile sources, eleven rubric cards, full persona context, the completion confirmation, preview invalidation, duplicate-ID rejection, weighted section selection, criterion deep dives, exact transcript navigation, source links, supported 0% display, unavailable grades, and mobile layout. An isolated browser test artifact verified a 70% weighted display; it was never persisted as a learner assessment. The learner `/coach` view used the same policy and evidence links. No browser exceptions or horizontal overflow were observed in those checks.

The user then authorized **three real assessments, at most nine model calls**. Exactly nine calls were made through `llm.py`, with no retries or additional assessment runs. Each used the unchanged, user-supplied David transcript and persona. Completion remained unknown; the suspected-heart-attack profile is a learning target and does not establish David's diagnosis.

| Profile | Sources supplied | Live result | Inspect actual run |
| --- | --- | --- | --- |
| General interview | 4 | Automated review rejected the grades | [Open report](http://127.0.0.1:5173/?run=lab-247418c06c5e47b984684c02c7b3f921) |
| Chest discomfort | 5 | Automated review rejected the grades | [Open report](http://127.0.0.1:5173/?run=lab-0b369d678f0c4640b66c29145f5c14a0) |
| Suspected heart attack exercise | 7 | Automated review rejected the grades | [Open report](http://127.0.0.1:5173/?run=lab-7f3362084968454b96365b33f0493009) |

All three reached integrity, grading and automated review without provider or response-validation exceptions. Source selection matched the fixed profiles. Code withheld proposals with invalid question references, missing student evidence, invalid applicability or unsupported feedback. The reviewer rejected all three assessments, leaving no published criterion grades. Spot checks found unsupported interpretations, including calling an ordinary smoking/drinking question jargon. Automated review repeated that interpretation. A complete-interview final percentage was not expected for this excerpt, but the unsupported interpretations are a separate grading-quality failure.

**Readiness:** deterministic arithmetic, validation and the tested UI flows pass. Live grading reliability has not passed validation. These three related runs are not a clinical accuracy benchmark or representative calibration set. Do not describe the assessment as ready for consequential student grading.

To inspect or test locally, open http://127.0.0.1:5173/, load David or upload a transcript, select a profile, then preview. Mark the complete-interview checkbox only for a genuinely complete interview. Inspect the rubric, sources and persona before running. Each new live run can make up to three model calls. Finished runs are cached; use Check result after a timeout. Click a section to inspect criteria and a quotation to open its transcript turn; the final weighted percentage is shown only when supported. The approved automated test budget above is exhausted.

### Follow-up: rejected user run and constrained generation

The user run `lab-bf9321b411534adf9a44fddba6cb9cce` completed its HTTP request and all three model stages. Automated review rejected invalid question references, patient-only evidence and unsupported feedback. Its ordinary smoking question was incorrectly labelled jargon. The user selected General, which also lacks the history section needed for the fixed weighted total. The UI now explains that profile limitation beside the selector.

Conversation prompt version `automatic-flow-4` now assesses whole-interview criteria with a null question anchor and separates `student_evidence` from contextual patient `evidence` during generation. The decoder combines exact citations into the existing internal report format; it does not invent text or bypass `validate()`. Diagnosis-claim chronology remains enforced separately. The generated schema fixes rubric keys, valid turn IDs, applicability branches, score/status combinations, empty evidence on withheld ratings, and nonempty student evidence on rated criteria. Feedback citations are restricted to student turns. The reviewer is instructed to assess the current validated findings rather than treating previously removed proposals in the audit log as continuing defects.

The shared `llm.py` gateway now accepts an optional strict response schema. Assessment uses it for the explicitly supported OpenAI gpt-4o-mini family and gpt-4o-2024-08-06; other configured models retain the JSON-mode path and code validation. There is no automatic retry or silent fallback after a strict-format rejection. This follows the documented `json_schema` response format; schema adherence alone cannot establish semantic correctness. [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat)

Offline checks cover schema closure, role-specific evidence IDs, zero/absence and applicability restrictions, evidence-preserving decoding, continuing rejection of patient-only credit, optional review corrections and the actual gateway request arguments. Existing tests remain unchanged. A new live assessment is required to verify the revised generator; the earlier rejected runs remain immutable.

The separately authorized one-run, three-call verification used the saved user conversation and complete-interview setting with the chest-discomfort profile. Run `lab-9e5d3d5fb9324c409da1257678234e75` completed all three strict-schema calls without provider or response-format errors, and the jargon misclassification disappeared. Review still rejected the grades because the scorer attempted to rate integrity-compromised criteria. Spot checks also found remaining weak interpretations of patient perspective and symptom timing, and closure was incorrectly treated as inapplicable. No grade was published. This is a remaining live-quality failure.

Follow-up prompt version `automatic-flow-5` and automatic rubric version 3 now make closure required and constrain known integrity-affected criteria to unassessable output branches in grading and review. Review instructions explicitly check cue chronology and the subject of clinical history questions. The existing code validator remains unchanged. These follow-up changes have offline coverage but have not been verified with another live run; the additional three-call budget was fully used. The model's semantic grading reliability remains unproven.

### Root-cause investigation of the next real failure

User run `lab-b1adee37d98644ae879b132d07bd87de` used prompt version 5, the chest-discomfort profile and a complete-interview setting. All three stages completed. The saved review request's current findings passed code validation, contained zero strengths and three valid action records, but also contained an audit entry for a strength already removed as `unsupported_feedback`. Review rejected the whole report with that same reason. This establishes that historical rejection data leaked into the review task; anchoring on that data is a plausible explanation for the model's verdict, not a proven account of its internal reasoning.

The integrity response also assigned the same patient quotations to both unavailable information and unreliable transcription. Most cited turns had no explicit unverified-transcription marker. It then blocked the entire relevant-history criterion, including reliable student smoking inquiries. Independently, the grader and reviewer misinterpreted smoking duration as partial evidence of chest-symptom timing and treated ordinary wording as an unclarified term. All stages used the same configured gpt-4o-mini model; this is not an independent clinical assessment panel. Schema conformance cannot detect these semantic mistakes. The earlier passing tests mainly demonstrated orchestration and structural safeguards, not grading validity.

The current review request excludes `validation_adjustments`; those records remain available in the report and trace. In conversation assessment, a transcription flag based solely on quotations also classified as missing patient information becomes a preserved, non-scoring observation. Contradictions and other integrity findings remain blocking; case-grounded integrity behavior is unchanged. This is paired with stronger source checks: explicitly unverified turns are masked only in grading/review, excluded from the generation citation IDs, and rejected by the code validator as rating/feedback/diagnosis evidence. Their IDs, positions, original text, metadata and raw integrity claims remain in the audit. A reliable student inquiry can therefore be assessed without assuming an unknown patient detail or crediting unverified words.

Prompt version `automatic-flow-6`, automatic rubric version 4 and a new policy fingerprint capture these changes. The weighted grading policy remains closure 60%, communication 15%, history 25%; missing required evidence still prevents a total, and a rejected review still withholds grades. No saved failed report has been rewritten or converted into a successful grade.

`fixtures/assessment_failures/review_audit_leak.json` contains selected fields from the actual failure, labelled as a historical failure rather than a clinical gold label. Regression tests replay its real provider outputs through the current adapters with provider access blocked; they verify the actual audit leak, uncertainty/reliability separation and rejection of unverified citations. The recorded reviewer rejection remains a rejection in that replay. Read-only diagnostics can inspect another completed run without inference:

    python -m grader.diagnostics --run lab-b1adee37d98644ae879b132d07bd87de

No new provider calls were made during this investigation. The revised workflow still requires live verification, plus a representative educator-labelled benchmark before grading reliability can be claimed. A comparison of reviewer configurations should specifically test the observed topic-confusion, cue-order and applicability errors; further repetitions of the same transcript alone cannot establish readiness.

### Transport timeouts and recovery

The next two user runs (`lab-c4087e70afbc4ec180057320f48bbc17` and `lab-b2a7724f5dd04f05841a8a29cb03d4ff`) failed with actual OpenAI `APITimeoutError`, at grading and review respectively. The former 60-second request deadline expired; those are transport failures, separate from model review rejection. The review-timeout run already has saved integrity and grading responses.

At the user's request, every assessment model call now has a five-minute (300-second) timeout. Other gateway callers retain the 60-second default. Automatic SDK retries remain disabled. A complete three-stage assessment can therefore take up to 15 minutes; the lab and coach assessment requests wait 915 seconds and the worker lease lasts 1050 seconds. A review-only retry still needs at most one call and five minutes. A timeout reports `provider_timeout`, the stage and its configured deadline rather than only generic provider unavailability. Historic timeout reports are recognized by their saved error type.

The lab's **Prepare review retry** action calls `POST /assessment-lab/runs/{id}/retry-preview` with the saved preview hash and creates a separate, unexecuted child preview. It copies the actual completed audit stages and pins their fingerprint; the original input, report and trace stay unchanged. The subsequent Run button shows the remaining model-call bound. A review retry reuses two stages and needs at most one new call; a grading retry reuses integrity and needs at most two. Exact request fingerprints are still checked by the existing cache adapter before reusing an inference. Changed source artifacts or mismatched inputs fail before a provider request. Imported JSON cannot set server-owned recovery metadata.

Preparing a retry is free of model calls; the user must explicitly Run it. Repeating Run on a finished child returns the stored result. This recovery applies to saved timeout/connection failures and the output-limit failures described below, never to semantic review rejection, and never publishes a grade before review. Offline tests cover both timeout stages, correct request limits, one-call review recovery, two-call grading recovery, input confirmation, cached-stage tampering, idempotency and immutable parent reports. No new provider call was made to validate transport recovery.

### Output truncation is separate from request timeouts

Run `lab-1b116a6144834147bcca1b00ca696524` failed at grading with the old gateway's `ValueError: Incomplete model response`. Its recorded grading call returned exactly 4,000 output tokens after 52.3 seconds on `gpt-4o-mini-2024-07-18`. This supports an output-limit diagnosis, rather than a five-minute timeout. The old gateway discarded the finish reason, so historical diagnosis is explicitly labelled as inferred from the saved error and usage; the original report stays unchanged.

For supported OpenAI structured-output models (`gpt-4o-mini`, its snapshots and `gpt-4o-2024-08-06`), grading and review now allow up to 12,000 output tokens; integrity retains 4,000. The [GPT-4o mini model specification](https://developers.openai.com/api/docs/models/gpt-4o-mini) lists a 16,384-token output maximum. Unknown models/providers keep the previous 4,000-token bound. These are ceilings, not target response lengths. The 300-second deadline and disabled SDK retries are unchanged. New incomplete completions carry only safe finish-reason and numeric usage metadata in the gateway exception, stage trace and report. No partial completion is parsed into grading evidence. `length` maps to `provider_output_limit`; other early stops map to `provider_incomplete_response`, distinct from semantic validation failures.

An output-limit failure can prepare a child retry with the exact completed prefix, subject to the same fingerprint, input confirmation and explicit Run gates. Historical recovery requires the exact old error, the matching failed-stage trace and a one-call-per-stage usage record showing 4,000 output tokens. Missing usage or other incomplete-response causes cannot use this path. Content-filter stops and semantic reviewer rejections cannot resume as output-limit retries. Session assessment output failures return HTTP 503 instead of publishing a permanent learner grade. Offline tests cover the gateway, token bounds, both retry stages, historical inference, immutable parent reports and session publication. No new live assessment was run to validate this fix.

The affected run used the **General interview** profile, which intentionally has no history-taking rubric. Its history section being not applicable is independent of truncation; select the matching clinical profile (Chest discomfort for this learning target) to include history-taking in the fixed weighted total. Changing profiles requires a fresh preview and all three stages; cached stages from a different rubric cannot be reused.

### Bounded response format after the 12,000-token failure

The user's retry `lab-b9379e1c87e64b44b124798edcfc1e47` generated exactly 12,000 output tokens in 156.3 seconds for the five-criterion General interview rubric and still ended with `finish_reason=length`. The logged 8,387 input tokens are separate from those 12,000 generated tokens. Increasing the output ceiling did not resolve the failure. The old wrapper discarded the partial response, so the exact generated content cannot be recovered or described as observed repetition.

Inspection found unbounded output lists for citations, flags, affected criteria and diagnostic claims. Closed JSON objects alone do not bound list length. Policy `bounded-evidence-1` and prompt `automatic-flow-7` now constrain every generated array and free-text field: at most two student quotations and two patient-context quotations per conversation rating, 120 characters per quotation, 240 per rationale, one existing student citation per feedback item, up to three strengths/actions, and null corrections for unchanged ratings. Other lists have explicit bounds based on their task or frozen transcript/rubric. Patient-context generation excludes unverified turns. Code still validates exact quotations, ordering, criterion applicability, source scope, scoring and review; these generation bounds do not relax any of those checks. They limit generated detail and may cause a model to withhold a rating when brief evidence cannot support it.

The output ceiling is back to 4,000 tokens for each stage; the 300-second timeout is unchanged. The updated policy fingerprint invalidates old previews and prevents recovery from reusing inference made against the unbounded format. The UI requests a fresh preview without starting a model call. Saved original failures remain immutable. Future length failures retain only a 1,000-character prefix, a 500-character suffix and the response character count in the restricted stage audit, so repetition or whitespace can be investigated. These untrusted excerpts are never parsed into findings, placed in the learner report, or sent to review. This fix has offline regression coverage; its live generation behavior has not yet been verified.

### Confirmed whitespace stall and early cancellation

The next user-run assessment, `lab-3120fefc849e4fa6bccf27a5b4d5ec1d`, used the bounded format and still exhausted 4,000 output tokens in 55 seconds. Its retained prefix contains the opening rating, score 2 and a short rationale, followed by `"question_turn_id":` and spaces. Its retained suffix consists entirely of spaces. The observed problem is a whitespace stall at that forced-null field, rather than evidence-list repetition in this recorded excerpt. The complete 4,143-character partial response was not retained, so claims about its unsaved middle would remain inference. `fixtures/assessment_failures/forced_null_whitespace.json` preserves the actual failure excerpt and usage, labelled as a failure.

Policy `bounded-evidence-2`, prompt `automatic-flow-8` remove server-owned null fields from generation. Whole-interview ratings omit `question_turn_id`, which the adapter supplies as null. Unrated ratings omit the always-null score, which the adapter also supplies. These fields remain present in the canonical report, and invalid supplied scores are preserved for validation to reject. Exact quotation, role, order, applicability and review checks remain intact. Case-level rated question IDs are still generated and validated. The changed policy requires a fresh preview.

Assessment requests now consume a streaming response only inside `llm.py`, requesting the final usage chunk. The gateway closes the stream after 128 consecutive JSON-whitespace characters outside strings, including a run split across chunks. Quoted whitespace and escaped quotes are handled separately. The response is rejected as `provider_incomplete_response` with safe `finish_reason=whitespace_loop`; no partial grades are produced and there is no automatic retry. Streams also check the five-minute deadline and always close on completion or failure. Other gateway callers retain their existing non-streaming behavior unless they opt in. A prematurely closed stream may not provide token usage: the call is recorded with NULL usage and `usage_summary.calls_without_usage`, never a fabricated zero-token claim. Provider billing may still apply. The 4,000-token ceiling remains unchanged.

Offline regressions replay the actual stalled prefix, stop after 128 received whitespace characters, verify stream closure and one request only, preserve valid quoted whitespace and final usage, and reject length stops, missing finish markers, disconnections and expired deadlines. Separate tests verify restored canonical nulls and rejection of an invalid score. No new live model call has been made to validate this latest change.

### Source-bound quotations after the citation failure

The user's next run, `lab-7b1fecbe04554966936afed608488b9f`, completed grading generation in 562 output tokens and 8.1 seconds. Validation then rejected the response: its opening and synthesis patient-context citations paired student quotations with patient turn IDs 19 and 25. It also labelled a patient chest-tightness statement as a student diagnostic hypothesis at turn 5, citing a communication curriculum as clinical support. The fatal citation check occurred in that diagnosis claim before individual rating containment. The validator correctly withheld all grades. The selected real input and outputs are preserved in `fixtures/assessment_failures/citation_mismatch.json`, labelled as a failure, and remain a failure in offline replay.

Policy `bound-quotations-1` and prompt `automatic-flow-9` now bind quotation choices to source turns during structured generation. Each shared `EvidenceTurn<id>` definition contains that fixed turn ID and literal source-text choices of at most 120 characters. Citation schemas select one complete pair through `anyOf`, with separate permitted student and patient branches. Long turns are split deterministically at spaces; selected text remains an exact substring. Each turn's choices are stored once in shared definitions and cannot be combined with another turn ID in a valid structured response. Unverified turns stay excluded from grading citations while remaining available to the integrity audit. Existing report citation fields, exact-match validation and learner evidence links are unchanged. A quote being real still does not prove it supports a rationale: semantic review remains required.

Diagnostic statements use a bound `statement` student citation in the generation format, which the adapter expands into the existing canonical turn ID and quotation without searching for or guessing a different turn. Conflicting supplied fields are rejected. General communication profiles cannot generate a `supported_hypothesis` classification without any clinical reference source; the clinical profile retains the earlier-inquiry, patient-evidence and clinical-source checks. The prompt explicitly distinguishes a student's disease proposal from a patient symptom report or an ordinary history question.

Request JSON is serialized compactly, preserving all criteria, source context and transcript content. The existing 48,000-byte message limit remains; an oversized request now records its stage and measured size. Offline checks exercise all three profiles through grading and review within that limit. They also verify that the actual mismatched pairs are excluded by the new generation schema, all offered pairs are verbatim and role-correct, diagnostic decoding preserves errors for validation rather than repairing them, and old failed artifacts remain unchanged. No new live API call was made for this fix; generation and semantic grading quality require live verification before success can be claimed.

### Omitted required inquiries and topic-specific anchors

Run `lab-262556c2d327468ea0dae5f2cb78ab0f` completed all three model stages but left radiation, triggers/relief and associated symptoms unassessed because those questions were never asked. The input was explicitly a complete interview and no student turn was explicitly marked unreliable. The reviewer supported those omissions, so three of six history criteria remained ungraded and the section and overall percentages were withheld. The same response overcredited symptom timing using smoking duration and awarded full synthesis/closure credit to a single smoking-history confirmation. Correct citation strings did not establish correct rubric interpretation. Selected real artifacts are preserved in `fixtures/assessment_failures/omitted_history.json` as a failure, not gold clinical labels.

Automatic rubric version 5 and prompt `automatic-flow-10` distinguish observable inquiry omissions from unavailable patient findings. When the interview is complete, at least one reliable student turn exists, no student speech is explicitly unreliable, and an integrity flag does not compromise a criterion, required automatic conversation criteria must receive a 0–2 rating in both grading and review generation. An omitted required inquiry uses zero. Excerpts, unreliable student speech, genuinely compromised criteria, optional applicability and custom/case rubrics retain abstention paths. Unrelated interrupted patient turns do not by themselves make student questions unobservable. No unassessed saved result is silently converted to zero.

Clinical cards now identify the presenting symptom explicitly and distinguish its location/quality/severity, episode timing, radiation, triggers/relief and associated features from cardiovascular risk-factor history. The anchors specify partial versus full exploration of the source-backed dimensions; smoking duration cannot earn symptom-timing credit. Closure anchors require the student's interview summary and an invitation to correct that summary, rather than another history question or a leading confirmation of one detail. A clear negative or unknown patient answer does not demand an unnecessary follow-up to earn inquiry credit. These are authored formative anchors derived from the existing source summaries, not newly inferred patient facts or validated examination standards.

The reviewer receives source quotations, criteria and proposed scores with neutral rationale placeholders, so it must independently justify scores instead of copying the scorer's persuasive narrative. Original scorer rationales remain in the audit. Unreachable schema definitions are removed to preserve the existing request-size bound; reachable constraints, transcript, source context and rubric content remain intact. Fixed weighting and percentage publication checks are unchanged: reliable zeros count as grades, while genuine uncertainty still withholds a total. The UI identifies results from an earlier rubric and offers a no-call updated preview; partial section cards show why they were withheld. Offline tests cover required zero-capable ratings, preserved abstention paths, independent-review input, zero-valued section arithmetic and immutable historical failures. Live semantic grading with the revised rules remains unverified; no new API calls were authorized or made.

### Assessment in the product Feedback screen

The product flow is now simulation → diagnosis/reflection → `POST /sessions/{id}/end` → `GET /sessions/{id}/debrief` → Feedback. The backend freezes the actual saved turns together with a deep copy of the engine's case and persona, their version identifiers and case-content fingerprint. The existing chest-tightness case selects the chest-discomfort rubric, including all six history criteria; other cases default to general unless explicitly configured. All three assessment stages receive the complete frozen case/persona context. Post-interview form answers are labelled separately and cannot establish spoken closure or replace elicited evidence.

Grading uses saved transcript words only. It must not assess audio, accent, tone, prosody, latency or playback. For new snapshots marked `assessment_evidence=transcript`, matched final patient text with `delivery_status=generated_unverified` is usable: that status describes playback uncertainty, not missing words. Interrupted, draft/unverified, unmatched and unknown-source turns still prevent a reliable full assessment. Historical snapshots retain their original delivery policy and grades are not rewritten. At Finish, the UI checks the saved conversation before declaring a successful transcript complete; an explicit incomplete handoff remains incomplete.

Feedback always fetches the authorized persisted result instead of trusting browser-cached grades. Opening or refreshing it makes no model call. It displays server-computed communication (15%), history-taking (25%), closure (60%) and overall percentages, section drill-downs, exact-quote transcript links, anchors, source summaries and the student's diagnosis/reflection. Raw private case/persona instructions remain server-side. A failed or unavailable request displays an error without substituting grades. Submission retries preserve the exact first submitted answers and wait up to 915 seconds for the three five-minute stage deadlines.

Prompt `automatic-flow-11` removes repeated instructions, and model input omits only duplicated administrative source-registry metadata when full reference content already covers every source. The full registry remains frozen in the audit. The 48,000-byte request and 4,000-token response ceilings remain unchanged. Offline data-flow checks used the full supplied 27-turn transcript with each of the four actual case/persona profiles; all three stage requests fit the request ceiling without truncating those inputs. Longer conversations/forms can still exceed the bound and must not be represented as graded successfully.

Verification: smoke check, production UI build and Python lint pass. Provider-blocked Python checks report **173 passed, 5 failed**, plus 62 passing subtests. Eight existing Node browser-script checks pass; the new frontend adapter test file cannot start because its TypeScript compiler import is unavailable in the installed toolchain. The five Python failures are two legacy TestClients rejected by main's loopback policy, two history fixture expectations (quality tags and merged role citations), and one new guard fixture that still treats finalized patient text with unverified playback as unusable. The user explicitly requested leaving these tests unchanged; these failures remain unresolved and the full suite is not green. Independent browser checks of the actual Feedback components verified percentage rendering including zero, all sections, source/turn links, mobile layout, read-only refresh, error handling and identical-payload retry with controlled transport and no model access. These are plumbing/UI checks, not clinical grading validation. No paid API calls were made for this integration.
