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
        observable="The student summarizes the interview's established presenting concern and relevant findings, then invites correction of that summary.",
        applicability="This interview task includes synthesis and closure; missing speech requires abstention.",
        anchors=[
            "No student synthesis of the interview. Continuing history questions or checking one detail is not closure.",
            "The student gives an accurate interview summary, but does not invite correction of that summary.",
            "The student gives an accurate interview summary and explicitly invites the patient to correct or add to it. A leading confirmation of one history detail does not meet this anchor.",
        ],
    )
    if snapshot.get("transcript_policy") != "as_recorded":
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
            "timing": ("Clarify the duration and frequency of the chest-discomfort episodes. Smoking duration or frequency is not symptom timing.", "nice_chest_history"),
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
            "scope": ("Relevant cardiovascular history" if key == "relevant_history" else
                      "Diagnostic reasoning" if key == "reasoning" else
                      "Chest-discomfort " + key.replace("_", " ")),
            "observable": observable,
            "applicability": "Source-backed history practice for the selected symptom profile, within the available transcript context.",
            "abstain_when": "Relevant student speech is unreliable, or an excerpt cannot establish absence. Missing patient answers do not prevent grading observable inquiry.",
            "allow_na": False,
            "anchors": [
                "No inquiry into this observable in the complete interview. Inquiry into another topic does not count.",
                "Inquiry matches this observable but is vague or leaves a material ambiguity unresolved.",
                "Clear inquiry into this observable; clarification where needed. A clear negative or unknown answer needs no extra follow-up.",
            ],
            "source_ids": [source],
        }
    if "clinical_reasoning" in criteria:
        criteria["clinical_reasoning"]["anchors"] = [
            "No supported reasoning in a complete interview",
            "A tentative explanation with limited supporting evidence",
            "A tentative hypothesis linked to earlier elicited evidence with uncertainty acknowledged",
        ]
    if profile == "chest_discomfort":
        focused_anchors = {
            "clinical_characterization": [
                "No inquiry about chest-discomfort location, quality or severity.",
                "Explores one or two of location, quality and severity.",
                "Explores location, quality and severity of chest discomfort, clarifying where needed.",
            ],
            "clinical_timing": [
                "No inquiry about chest-discomfort episode duration or frequency. Smoking chronology does not count.",
                "Asks about chest-discomfort episode duration or frequency but does not establish both.",
                "Explores chest-discomfort episode duration and frequency, clarifying ambiguity when needed.",
            ],
            "clinical_triggers_relief": [
                "Does not explore what provokes or relieves the chest discomfort.",
                "Asks about provoking factors or relief but does not address both.",
                "Explores both provoking and relieving factors for the chest discomfort.",
            ],
            "clinical_relevant_history": [
                "No relevant cardiovascular history or risk factors explored.",
                "Explores part of the required history, such as smoking, but leaves cardiovascular history or other relevant scope unaddressed.",
                "Explores cardiovascular history and relevant risk factors, including the disclosed smoking history.",
            ],
        }
        for key, anchors in focused_anchors.items():
            criteria[key]["anchors"] = anchors
    if snapshot.get("transcript_policy") == "as_recorded":
        # These cards define the saved record as the entire grading scope. Legacy
        # excerpt/delivery abstentions contradict that policy and confuse review.
        abstentions = {
            "opening": "Withhold only if the saved words cannot be interpreted. No invitation in this record scores zero.",
            "clarification": "Withhold if a cue cannot be interpreted. No unclear cue is not applicable.",
            "patient_perspective": "Withhold if a possible concern cannot be interpreted. Ignoring an expressed concern scores zero.",
            "clear_language": "Withhold if wording cannot be interpreted or translation hides it. Do not judge audio delivery.",
            "synthesis": "No summary in the saved record scores zero. Withhold only if its meaning cannot be established.",
        }
        criteria["synthesis"]["applicability"] = "This saved interview includes synthesis and closure assessment."
        for key, card in criteria.items():
            card["abstain_when"] = abstentions.get(key, "No matching inquiry in this record scores zero. Unknown patient answers do not erase inquiry credit.")
            if key.startswith("clinical_"):
                card["applicability"] = "History-taking within the complete saved grading scope."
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
    release = Release(
        **{key: snapshot.get(key) for key in ("case_id", "case_version", "persona_id", "persona_version")},
        assessment_scope="conversation",
        transcript_policy=snapshot.get("transcript_policy", "verified"),
        rubric_version="automatic-flow-6-" + profile,
        source_version="source-backed-2026-11-28.2",
        prompt_version="automatic-flow-16",
        objective="Assess observable question flow, communication, and synthesis/closure using the supplied transcript and fixed source-backed criteria.",
        learner_level=snapshot.get("learner_level") or "Unspecified; avoid level-specific assumptions",
        symptom="Use only the complaint established in the transcript",
        facts_and_disclosure=[],
        communication_traits="Use the supplied persona context when available; assess observable verbal behavior without stereotypes.",
        persona_context=snapshot.get("persona_context") or {},
        sources=sources,
        criteria=criteria,
        reference_context=references,
        assessor_prompt="""Apply the fixed cards to the full ordered transcript; return output_schema.
These authored formative anchors are not clinically validated. Judge connected questions, follow-up,
clarification and reasoning from previously elicited evidence; no fixed question order is required.
Interpret brief answers, recall and jargon requests within the supplied persona, without stereotypes.
Only saved text is observed. Under verified policy, interrupted/unverified text is unreliable.
Under as_recorded policy, every saved fragment is eligible verbatim; score only what the saved words demonstrate.
Recording gaps and interruptions are limitations, not student errors; never complete a fragment or infer missing speech.
Missing timestamps prohibit timing judgments.
For complete interviews with reliable student speech, rate every required inquiry. An omitted inquiry scores 0,
not unable_to_assess or not_applicable. Cite relevant student speech defining the checked scope and explain
the omission; the citation does not pretend the missing question occurred. Negative or unknown patient
answers permit appropriate inquiry credit. Missing case details alone cannot become student penalties.
Under verified policy, if transcript_complete is not true, do not issue zero scores. Credit observed behavior; withhold judgments
requiring absent context, especially closure. Genuine unreliable evidence still requires abstention.
Under as_recorded policy the grading scope is the complete saved record regardless of capture completeness.
A zero then means not demonstrated in that record, not proof about unsaved speech or the whole encounter.
Apply each card's exact observable. Smoking chronology is not chest-discomfort episode timing.
A reason-for-visit question or volunteered complaint alone does not explore location, quality or severity.
Closure needs the student's interview summary and invitation to correct that summary. A continuing history
question, smoking-detail confirmation or 'right?' on one detail is not interview closure.
Credit patient perspective only for a student response AFTER the concern. An earlier opening cannot explore it.
Opening covers establishing the presenting concern, not just greeting. Ordinary understandable questions
are not jargon. A jargon penalty needs an identifiable technical term and the barrier in that exact anchor.
List only explicit student disease proposals in diagnosis_claims, using their exact statement citation;
otherwise return []. Patient symptoms, routine questions and smoking summaries are not diagnoses.
A supported_hypothesis needs earlier student inquiry, earlier patient information and a clinical source.
An isolated diagnosis earns no reasoning credit. Profiles are learning targets; patient disease requires
explicit case truth. Sources cannot supply patient facts; clinical certainty may require diagnostic tests.
These whole-interview ratings omit question_turn_id (server sets null). Select literal student quotations
in student_evidence and optional patient context in evidence, using the correct turn's choices. Patient
statements alone cannot prove listening, empathy or exploration. Feedback must reuse that criterion's
student citation. Empty patient-context evidence is allowed; do not put student quotes there.
Use not_applicable only when permitted. For unrated statuses omit score and question_turn_id (server
sets null) and return empty evidence/student_evidence. Give no feedback without proper student evidence.
""",
    )
    if release.transcript_policy == "as_recorded":
        release.assessor_prompt = """Grade the full saved record against each fixed card; return output_schema.
This is formative feedback, not clinical validation. Include every recorded fragment literally.
Zero means not demonstrated in the saved record; never reconstruct missing speech or penalize recording defects.
Credit appropriate inquiry despite negative/unknown answers. No fixed question order or preferred personality.
Judge exact topics: smoking chronology is not symptom timing; a broad complaint question is not specific symptom exploration.
An open invitation to share a concern can earn opening credit after a greeting. Patient-volunteered details do not earn history credit.
Closure requires an interview summary and invitation to correct it; one smoking check or 'right?' is not closure.
Patient-perspective credit requires responding AFTER the concern; an earlier opening cannot explore a later cue.
Ordinary history questions, brief greetings and awkward phrasing are not jargon. A penalty needs the exact
anchor's technical term and language barrier; poor history coverage is scored in its own criteria.
Diagnoses require explicit student disease proposals; otherwise diagnosis_claims=[]. Symptoms/questions are not diagnoses.
Supported reasoning needs earlier student inquiry, earlier patient evidence and a clinical source, not a guessed label.
Use exact student_evidence and optional patient context in evidence. Patient words alone prove no student behavior.
Feedback must reuse that criterion's student citation. Omit question_turn_id and unrated score; server supplies nulls.
Use not_applicable only when allowed; omitted required inquiries are not inapplicable. No evidence-free feedback.
"""
    return release


def prepare(snapshot: dict, profile: str) -> dict:
    import os

    import llm
    from grader.assessment import ASSESSMENT_POLICY, PROMPT_PROTOCOL, fingerprint

    provider, model = llm.text_model()
    prepared = {
        **{key: value for key, value in snapshot.items()
           if key not in {"resume_source_run_id", "resume_cache_sha256", "resume_plan"}},
        "assessment_profile": profile,
        "assessment_evidence": "transcript",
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
    from grader.scoring import CURRENT_VERSION, grading_policy

    prepared["grading_policy"] = grading_policy(prepared["release"]["criteria"], version=CURRENT_VERSION)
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
