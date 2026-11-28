"""Automatic, source-backed transcript assessment without per-session human approval."""
import argparse
import json
from pathlib import Path

from grader.knowledge import Resource
from grader.resource_catalog import DRAFT_CARDS, SOURCES

CLINICAL_SOURCES = {
    "nhlbi_heart_attack": {
        "title": "NHLBI Heart Attack Symptoms", "url": "https://www.nhlbi.nih.gov/health/heart-attack/symptoms",
        "version": "Updated 2022-03-24; accessed 2026-11-28", "locator": "What are the symptoms of a heart attack?",
        "kind": "clinical", "purpose": "clinical_reference",
        "summary": "Possible features include chest discomfort, discomfort in the arms, back, shoulders, neck, jaw or upper abdomen, breathlessness, sweating, fatigue, nausea, vomiting and light-headedness.",
        "scope_limits": "Presentations vary and symptoms may be mild or absent. The list defines inquiry topics, without establishing this patient's findings or diagnosis.",
        "rights": "NHLBI source link and authored paraphrase stored. Review terms before reusing original media.",
    },
    "aha_heart_attack": {
        "title": "American Heart Association Warning Signs of a Heart Attack",
        "url": "https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack",
        "version": "Reviewed 2024-12-12; accessed 2026-11-28", "locator": "Catch the signs early",
        "kind": "clinical", "purpose": "clinical_reference",
        "summary": "Chest discomfort may involve pressure or squeezing, persist for minutes or recur. Discomfort may spread to other upper-body locations. Breathlessness may accompany chest discomfort or occur independently.",
        "scope_limits": "Use for targeted history exploration. Patient findings require transcript or case evidence.",
        "rights": "American Heart Association copyright. Authored summary and link stored.",
    },
    "nhs_heart_attack": {
        "title": "NHS Heart attack", "url": "https://www.nhs.uk/conditions/heart-attack/",
        "version": "Reviewed 2026-03-31; accessed 2026-11-28", "locator": "Symptoms; How a heart attack is diagnosed",
        "kind": "clinical", "purpose": "clinical_reference",
        "summary": "Symptoms may include chest pain spreading to the arm, neck or jaw, breathlessness, nausea and sweating. ECG and blood tests are used to establish a heart attack.",
        "scope_limits": "Conversation supports assessment of history and tentative reasoning. A symptom checklist cannot establish diagnostic certainty.",
        "rights": "NHS source link and authored paraphrase stored. Record terms for reuse of original content.",
    },
}


def build_context(snapshot: dict):
    from grader.assessment import Release

    profile = snapshot.get("assessment_profile", "general")
    if profile not in {"general", "suspected_heart_attack"}:
        raise ValueError("Unknown assessment profile")
    selected = ("opening", "clarification", "patient_perspective", "clear_language", "synthesis")
    criteria = {key: dict(DRAFT_CARDS[key]) for key in selected}
    for card in criteria.values():
        card["abstain_when"] += " For an excerpt, withhold absence-based penalties when relevant context may be missing."
    if profile == "suspected_heart_attack":
        topics = {
            "chest_discomfort": ("Explore the character and time course of chest discomfort.", "aha_heart_attack"),
            "radiation": ("Ask whether discomfort spreads and clarify its location.", "nhlbi_heart_attack"),
            "breathlessness": ("Explore shortness of breath in the patient's account.", "nhlbi_heart_attack"),
            "associated_symptoms": ("Explore relevant associated features such as sweating, nausea or light-headedness.", "nhlbi_heart_attack"),
            "reasoning": ("Link earlier elicited information to a tentative hypothesis while acknowledging diagnostic uncertainty.", "nhs_heart_attack"),
        }
        for key, (observable, source) in topics.items():
            criteria["clinical_" + key] = {
                "scope": key.replace("_", " ").capitalize(), "observable": observable,
                "applicability": "Source-backed suspected-heart-attack history practice, within the transcript's available context.",
                "abstain_when": "Relevant speech is unreliable, the patient cannot supply the requested detail, or an excerpt cannot establish absence.",
                "allow_na": False, "anchors": ["Inquiry or reasoning absent in a complete interview",
                    "Relevant inquiry or reasoning attempted with limited follow-through",
                    "Relevant inquiry clarified, or a tentative hypothesis supported by earlier elicited evidence"],
                "source_ids": [source],
            }
    ids = {source for card in criteria.values() for source in card["source_ids"]}
    catalog = {**SOURCES, **CLINICAL_SOURCES}
    references = {key: Resource.model_validate(catalog[key]) for key in ids}
    sources = {key: {
        "version": resource.version, "locator": resource.locator, "rights": resource.rights,
        "rationale": "Automatic selection for a fixed source-backed formative criterion.",
        "kind": resource.kind, "validation_status": "source_verified",
    } for key, resource in references.items()}
    return Release(
        **{key: snapshot.get(key) for key in ("case_id", "case_version", "persona_id", "persona_version")},
        assessment_scope="conversation", rubric_version="automatic-flow-1-" + profile,
        source_version="source-backed-2026-11-28", prompt_version="automatic-flow-1",
        objective="Assess observable question flow and communication using the supplied transcript and fixed source-backed criteria.",
        learner_level=snapshot.get("learner_level") or "Unspecified; avoid level-specific assumptions",
        symptom="Use only the complaint established in the transcript", facts_and_disclosure=[],
        communication_traits="Use the supplied persona context when available; assess observable verbal behavior without stereotypes.",
        persona_context=snapshot.get("persona_context") or {}, sources=sources, criteria=criteria,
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
List every diagnostic statement in diagnosis_claims. For a supported_hypothesis, cite both earlier student
inquiry and earlier patient information. An isolated disease label earns no supported-reasoning credit.
The suspected-heart-attack profile is a learning target and does not identify this patient's disease.
Absence of symptoms alone cannot rule it out. Clinical certainty requires evidence beyond this interview.
""",
    )


def prepare(snapshot: dict, profile: str) -> dict:
    import os
    import llm
    from grader.assessment import ASSESSMENT_POLICY, PROMPT_PROTOCOL, fingerprint

    provider, model = llm.text_model()
    prepared = {**snapshot, "assessment_profile": profile, "provider": provider, "model": model,
                "protocol": PROMPT_PROTOCOL, "policy_sha256": fingerprint(ASSESSMENT_POLICY),
                "mock": os.getenv("MOCK") == "1" or bool(snapshot.get("mock"))}
    if snapshot.get("assessment_release_sha256"):
        raise ValueError("Use the pinned case release for this input, or explicitly prepare a separate conversation-only input")
    prepared["release"] = build_context(prepared).model_dump()
    return prepared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=["general", "suspected_heart_attack"], default="general")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--runs", type=int, choices=[1])
    args = parser.parse_args()
    if not args.prepare_only and (not args.confirm or args.runs != 1):
        parser.error("A paid assessment requires --confirm --runs 1")
    from dotenv import load_dotenv
    load_dotenv()
    snapshot = json.loads(args.input.read_text(encoding="utf-8"))
    prepared = prepare(snapshot, args.profile)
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
