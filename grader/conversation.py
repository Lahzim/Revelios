"""Automatic, source-backed transcript assessment without per-session human approval."""

import argparse
import json
from pathlib import Path

from grader.knowledge import Resource
from grader.resource_catalog import DRAFT_CARDS, SOURCES

PROFILES = ("general", "chest_discomfort", "suspected_heart_attack")

CLINICAL_SOURCES = {
    "nice_chest_history": {
        "title": "NICE CG95: Recent-onset chest pain of suspected cardiac origin",
        "url": "https://www.nice.org.uk/guidance/cg95/chapter/recommendations",
        "version": "CG95, recommendation 1.3.2.1 [2010]; checked 2026-11-28",
        "locator": "1.3.2.1, Clinical assessment, history-taking elements",
        "kind": "clinical",
        "purpose": "clinical_reference",
        "summary": "Chest-pain history includes location, spread, severity, episode duration and frequency, provoking and relieving factors, associated breathlessness, cardiovascular history and risk factors.",
        "scope_limits": "Adapt history questions to reported chest discomfort. The referenced section addresses stable chest pain; symptom history alone cannot classify an uncharacterized presentation as stable or establish a cardiac cause.",
        "rights": "NICE copyright and notice of rights apply. Authored paraphrase and source locator stored.",
    },
    "nhlbi_heart_attack": {
        "title": "NHLBI Heart Attack Symptoms",
        "url": "https://www.nhlbi.nih.gov/health/heart-attack/symptoms",
        "version": "Updated 2022-03-24; accessed 2026-11-28",
        "locator": "What are the symptoms of a heart attack?",
        "kind": "clinical",
        "purpose": "clinical_reference",
        "summary": "Possible features include chest discomfort, discomfort in the arms, back, shoulders, neck, jaw or upper abdomen, breathlessness, sweating, fatigue, nausea, vomiting and light-headedness.",
        "scope_limits": "Presentations vary and symptoms may be mild or absent. The list defines inquiry topics, without establishing this patient's findings or diagnosis.",
        "rights": "NHLBI source link and authored paraphrase stored. Review terms before reusing original media.",
    },
    "aha_heart_attack": {
        "title": "American Heart Association Warning Signs of a Heart Attack",
        "url": "https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack",
        "version": "Reviewed 2024-12-12; accessed 2026-11-28",
        "locator": "Catch the signs early",
        "kind": "clinical",
        "purpose": "clinical_reference",
        "summary": "Chest discomfort may involve pressure or squeezing, persist for minutes or recur. Discomfort may spread to other upper-body locations. Breathlessness may accompany chest discomfort or occur independently.",
        "scope_limits": "Use for targeted history exploration. Patient findings require transcript or case evidence.",
        "rights": "American Heart Association copyright. Authored summary and link stored.",
    },
    "nhs_heart_attack": {
        "title": "NHS Heart attack",
        "url": "https://www.nhs.uk/conditions/heart-attack/",
        "version": "Reviewed 2026-03-31; accessed 2026-11-28",
        "locator": "Symptoms; How a heart attack is diagnosed",
        "kind": "clinical",
        "purpose": "clinical_reference",
        "summary": "Symptoms may include chest pain spreading to the arm, neck or jaw, breathlessness, nausea and sweating. ECG and blood tests are used to establish a heart attack.",
        "scope_limits": "Conversation supports assessment of history and tentative reasoning. A symptom checklist cannot establish diagnostic certainty.",
        "rights": "NHS source link and authored paraphrase stored. Record terms for reuse of original content.",
    },
}


def build_context(snapshot: dict):
    from grader.assessment import Release

    profile = snapshot.get("assessment_profile", "general")
    if profile not in PROFILES:
        raise ValueError("Unknown assessment profile")
    selected = ("opening", "clarification", "patient_perspective", "clear_language", "synthesis")
    criteria = {key: dict(DRAFT_CARDS[key]) for key in selected}
    criteria["synthesis"].update(
        allow_na=False,
        applicability="This interview task includes synthesis and closure; missing speech requires abstention.",
    )
    for card in criteria.values():
        card["abstain_when"] += (
            " For an excerpt, withhold absence-based penalties when relevant context may be missing."
        )
    topics = {}
    if profile == "chest_discomfort":
        topics = {
            "characterization": (
                "Clarify where the discomfort is, what it feels like and how severe it is.",
                "nice_chest_history",
            ),
            "timing": ("Clarify episode duration and frequency in the patient's account.", "nice_chest_history"),
            "radiation": ("Ask whether discomfort spreads and clarify where.", "nice_chest_history"),
            "triggers_relief": ("Explore what brings on the discomfort and what relieves it.", "nice_chest_history"),
            "associated_symptoms": (
                "Ask about associated symptoms, including breathlessness when relevant.",
                "nice_chest_history",
            ),
            "relevant_history": (
                "Explore relevant cardiovascular history and risk factors, including the disclosed smoking history.",
                "nice_chest_history",
            ),
        }
    elif profile == "suspected_heart_attack":
        topics = {
            "chest_discomfort": ("Explore the character and time course of chest discomfort.", "aha_heart_attack"),
            "radiation": ("Ask whether discomfort spreads and clarify its location.", "nhlbi_heart_attack"),
            "breathlessness": ("Explore shortness of breath in the patient's account.", "nhlbi_heart_attack"),
            "associated_symptoms": (
                "Explore relevant associated features such as sweating, nausea or light-headedness.",
                "nhlbi_heart_attack",
            ),
            "reasoning": (
                "Link earlier elicited information to a tentative hypothesis while acknowledging diagnostic uncertainty.",
                "nhs_heart_attack",
            ),
        }
    for key, (observable, source) in topics.items():
        criteria["clinical_" + key] = {
            "scope": key.replace("_", " ").capitalize(),
            "observable": observable,
            "applicability": "Source-backed history practice for the selected symptom profile, within the available transcript context.",
            "abstain_when": "Relevant student speech is unreliable, the rating requires unavailable information, or an excerpt cannot establish absence. Preserve credit for reliable relevant inquiry when a patient cannot answer.",
            "allow_na": False,
            "anchors": [
                "Relevant inquiry absent in a complete interview",
                "Relevant inquiry attempted with limited follow-through",
                "Relevant inquiry clarified through follow-up",
            ],
            "source_ids": [source],
        }
    if "clinical_reasoning" in criteria:
        criteria["clinical_reasoning"]["anchors"] = [
            "No supported reasoning in a complete interview",
            "A tentative explanation with limited supporting evidence",
            "A tentative hypothesis linked to earlier elicited evidence with uncertainty acknowledged",
        ]
    ids = {source for card in criteria.values() for source in card["source_ids"]}
    catalog = {**SOURCES, **CLINICAL_SOURCES}
    references = {key: Resource.model_validate(catalog[key]) for key in sorted(ids)}
    sources = {
        key: {
            "version": resource.version,
            "locator": resource.locator,
            "rights": resource.rights,
            "rationale": "Automatic selection for a fixed source-backed formative criterion.",
            "kind": resource.kind,
            "validation_status": "source_verified",
        }
        for key, resource in references.items()
    }
    return Release(
        **{key: snapshot.get(key) for key in ("case_id", "case_version", "persona_id", "persona_version")},
        assessment_scope="conversation",
        rubric_version="automatic-flow-4-" + profile,
        source_version="source-backed-2026-11-28.2",
        prompt_version="automatic-flow-9",
        objective="Assess observable question flow, communication, and synthesis/closure using the supplied transcript and fixed source-backed criteria.",
        learner_level=snapshot.get("learner_level") or "Unspecified; avoid level-specific assumptions",
        symptom="Use only the complaint established in the transcript",
        facts_and_disclosure=[],
        communication_traits="Use the supplied persona context when available; assess observable verbal behavior without stereotypes.",
        persona_context=snapshot.get("persona_context") or {},
        sources=sources,
        criteria=criteria,
        reference_context=references,
        assessor_prompt="""Apply the fixed source-backed cards to the full ordered transcript. Return the output schema.
These authored anchors support automatic formative feedback. No clinical validation is implied.
Judge how questions connect, whether the student follows up answers and concerns, clarifies ambiguity,
and supports tentative hypotheses with previously elicited information. A fixed question order is unnecessary.
An inquiry into a symptom does not require that symptom to be present. Give appropriate inquiry credit
even if the answer is negative. Do not infer patient facts from the reference sources or intended disease.
Account for the supplied persona, including brief answers, ordinary recall, and requests to clarify jargon.
Treat interrupted/unverified speech as unreliable. Unknown timestamps prevent timing-based judgments only.
transcript_complete=null means completion is unknown. For excerpts, cite observed behaviors and abstain
on claims of absence, especially closure. Missing medical details in the simulation cannot become penalties.
If transcript_complete is not true, do not issue zero scores. Use unable_to_assess with score null
when missing context prevents a rating, while crediting demonstrated behaviors where evidence permits.
List only explicit student proposals of a disease or diagnostic label in diagnosis_claims, with the exact
student statement in the statement citation. A patient's symptom report, an ordinary history question,
and a smoking-history summary are not student diagnoses. If there is no student diagnostic label, return [].
For a supported_hypothesis, cite both earlier student
inquiry and earlier patient information. An isolated disease label earns no supported-reasoning credit.
A selected clinical profile defines a learning target. The patient's illness requires explicit case truth.
Interpret symptom absence using the selected clinical sources. Clinical certainty may require diagnostic tests.
These are whole-interview ratings: omit question_turn_id; the server sets it to null. Put exact student quotations
in student_evidence, and optional patient context in evidence, using each turn's own quotation choice.
Leave evidence empty when no patient context is needed; never repeat student speech as patient context.
Patient statements alone
cannot demonstrate a student's listening, empathy or symptom exploration. Feedback evidence must
quote the student and reuse a citation in that criterion's evidence or student_evidence.
Opening covers the exchange that establishes the presenting concern, not only the first greeting.
Do not call ordinary understandable history questions jargon. A 0 or 1 jargon-anchor rating needs
an identifiable technical term and evidence of the language barrier described by that exact anchor.
When language is understandable in context, apply that anchor rather than inventing a jargon problem.
For a zero in a complete interview, cite relevant observed student speech and explain the scope of
the absence judgment. If reliable evidence is unavailable, use unable_to_assess rather than guessing.
Use not_applicable only when the criterion allows it. Missing symptom inquiry is not inapplicability.
For unable_to_assess or not_applicable, omit score and question_turn_id; the server sets both to null.
Use empty evidence and student_evidence lists. Return empty feedback arrays if no properly evidenced feedback is available.
""",
    )


def prepare(snapshot: dict, profile: str) -> dict:
    import os

    import llm
    from grader.assessment import ASSESSMENT_POLICY, PROMPT_PROTOCOL, fingerprint

    provider, model = llm.text_model()
    prepared = {
        **{key: value for key, value in snapshot.items()
           if key not in {"resume_source_run_id", "resume_cache_sha256", "resume_plan"}},
        "assessment_profile": profile,
        "provider": provider,
        "model": model,
        "protocol": PROMPT_PROTOCOL,
        "policy_sha256": fingerprint(ASSESSMENT_POLICY),
        "mock": os.getenv("MOCK") == "1" or bool(snapshot.get("mock")),
    }
    if snapshot.get("assessment_release_sha256"):
        raise ValueError(
            "Use the pinned case release for this input, or explicitly prepare a separate conversation-only input"
        )
    prepared["release"] = build_context(prepared).model_dump()
    from grader.scoring import grading_policy

    prepared["grading_policy"] = grading_policy(prepared["release"]["criteria"])
    return prepared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--runs", type=int, choices=[1])
    args = parser.parse_args()
    if not args.prepare_only and (not args.confirm or args.runs != 1):
        parser.error("A paid assessment requires --confirm --runs 1")
    from dotenv import load_dotenv

    load_dotenv()
    snapshot = json.loads(args.input.read_text(encoding="utf-8"))
    prepared = prepare(snapshot, args.profile or snapshot.get("assessment_profile", "general"))
    with args.output.open("x", encoding="utf-8") as handle:
        result = prepared
        if not args.prepare_only:
            from db import store
            from grader.assessment import assess

            store.init_db()
            result = assess(prepared)
        handle.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
