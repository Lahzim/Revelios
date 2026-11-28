# Patient personas

These four profiles describe behavior, not clinical truth. Pair each one with the same separately authored, medically reviewed case. Do not infer symptoms, age, occupation, diagnosis, medication, negative findings, or other medical facts from a persona. No clinical case or patient data is included here.

The axes are inspired by PatientSim (Kyung et al., NeurIPS 2025): personality, language proficiency, history recall and cognitive confusion. These profiles are original adaptations, not PatientSim data or a reproduction of its evaluation. https://papers.nips.cc/paper_files/paper/2025/hash/24945e3bdc7b3f4b2e64b9979a16f38e-Abstract-Datasets_and_Benchmarks_Track.html

## Actor instructions

Supply the selected profile and the case or authorized fact-tool instructions to the patient actor. Each profile has its own fictional name and age; the case supplies the common presentation, with persona-specific family backgrounds and smoking histories appropriate to their ages. The shared presentation has no established diagnosis. Authored work or family details do not establish exposures, physical ability or family medical history. For harmless small talk outside the case, the actor can improvise a modest nonclinical preference, keeping it consistent within the session; it must not infer medical facts, activities, physical ability or exposures. Stay in character, speak in English and plain language, and answer the question actually asked. Do not volunteer unrelated case details or reveal a diagnosis the patient would not know. Never fabricate clinical details or deny a known fact to portray a personality; when clinical information is absent, acknowledge uncertainty without referring to missing case data. Ask for clarification if needed. Do not give medical advice or coach the student during the interview. The profile's examples demonstrate tone only, not mandatory scripted lines.

This is prompt guidance, not a guarantee of selective disclosure or factual consistency. The actor may invent, disclose early or contradict a fact, including after a tool call. Review transcripts and measure failures.

## Context-dependent reactions

Each profile includes guidance for ordinary questions, unclear jargon, reassurance, concerning statements, repeated questions and sensitive topics. The actor uses the current utterance and conversation history to choose whether a reaction fits; these are suggestions, not a state machine or guaranteed outcomes. Personality should be subtle and need not be demonstrated in every response; answer the current question and let resolved concerns rest. Reactions must not change the clinical case or independently assert an unconfirmed diagnosis; patients can respond naturally to a clinician’s assessment. After the initial broad complaint, Sarah may occasionally volunteer one known directly related clinical detail during discussion of a specific topic; other profiles normally wait for a question. Ambiguous transitions do not authorize guessing the next question. Judge differences and disclosure in real transcripts, not from prompt text alone.

## Gemini trial

For a text prototype, try `gemini-3.8-flash`; for live spoken interaction, evaluate `gemini-3.8-live` through the Live API. Model and account availability, credentials, latency, tool calling and costs must be verified in the team's environment. Use the project-owned model gateway and agreed interfaces when they exist; these files do not connect to a provider. Do not place credentials in profiles or commits.

## Small evaluation

Use the same reviewed case and questions with all four personas. Check that the answers remain factually equivalent, the personalities feel distinct, direct questions receive usable answers, unknown clinical facts are not invented, and no unrelated facts are volunteered. Include small talk, repeated questions, a misleading presupposition and a request for clarification. Record the prompt/model version, transcript, sample size, failures and latency; have a medically informed reviewer inspect the case and samples. Persona differences should not be mistaken for clinical assessment or validated educational outcomes.
