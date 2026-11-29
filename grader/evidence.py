"""Keep source reliability separate from the patient's ability to recall a detail."""

import re
from copy import deepcopy

UNRELIABLE_QUALITY = frozenset({"interrupted_or_unverified", "unreliable", "inaudible"})
INQUIRY_CRITERIA = frozenset({
    "clinical_characterization", "clinical_timing", "clinical_radiation", "clinical_triggers_relief",
    "clinical_associated_symptoms", "clinical_relevant_history", "clinical_chest_discomfort", "clinical_breathlessness",
})


def is_bare_opening(text: str, patient_name: str = "") -> bool:
    """Recognize only a small, closed set of greetings/general agenda requests.

    This is a negative evidence guard, not a clinical-language classifier.
    Any unknown clause, language or targeted question is left for semantic review.
    Work on a copy; the original transcript and quotations remain unchanged.
    """
    value = text.casefold().replace("’", "'")
    if patient_name:
        value = re.sub(r"(?<!\w)" + re.escape(patient_name.casefold()) + r"(?!\w)", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    if not value:
        return False
    recognized = False
    for clause in re.split(r"[.!?;\n]+", value):
        clause = clause.strip(" ,:")
        original_clause = clause
        for _ in range(3):
            clause = re.sub(r"^(?:hi|hello|hey|good morning|good afternoon|good evening|nice to meet you)\b[ ,:]*", "", clause)
        if not clause:
            recognized = recognized or bool(original_clause)
            continue
        clause = re.sub(
            r"^(?:(?:can|could|would) you (?:please )?(?:briefly )?tell me |"
            r"why don't (?:you|we) (?:briefly )?(?:start by )?(?:tell|telling) me |"
            r"(?:please )?(?:briefly )?tell me )", "", clause,
        )
        if clause not in {
            "what's wrong", "what is wrong", "what's bothering you", "what is bothering you",
            "what brings you here", "why are you here", "where shall we start", "how are you", "how are you feeling",
        }:
            return False
        recognized = True
    return recognized


def bare_opening_turn_ids(release, turns: list[dict]) -> set[int]:
    persona = getattr(release, "persona_context", {}) or {}
    name = (persona.get("identity") or {}).get("name", "")
    return {turn["id"] for turn in turns if turn["role"] == "student" and is_bare_opening(turn["text"], name)}


def excluded_turn_ids(turns: list[dict], *, as_recorded: bool = False) -> set[int]:
    if as_recorded:
        return set()
    return {turn["id"] for turn in turns if isinstance(turn.get("transcription_quality"), str)
            and turn["transcription_quality"] in UNRELIABLE_QUALITY}


def grading_transcript(turns: list[dict], *, as_recorded: bool = False) -> list[dict]:
    """Preserve every position/ID; only the legacy verified policy masks text."""
    excluded = excluded_turn_ids(turns, as_recorded=as_recorded)
    return [
        {**turn, "text": "[Unverified speech excluded from grading]", "excluded_from_assessment": True}
        if turn["id"] in excluded else dict(turn)
        for turn in turns
    ]


def separate_unsupported_contradictions(flags: list[dict], turns: list[dict]):
    """A conversation-consistency flag needs two distinct patient witnesses.

    This is a necessary source check, not proof of a logical conflict. Exact
    quotes and semantic relevance still need validation and independent review.
    Student misunderstandings belong in performance ratings, not patient truth.
    """
    by_id = {turn["id"]: turn for turn in turns}
    accepted, observations = [], []
    for original in flags:
        refs = original.get("evidence", [])
        if original["reason"] == "contradiction" and (
            len({ref["turn_id"] for ref in refs}) < 2
            or any(by_id.get(ref["turn_id"], {}).get("role") != "patient" for ref in refs)
        ):
            observations.append({
                "kind": "rejected_contradiction_proposal",
                "reason": "The proposed transcript contradiction did not cite two distinct patient statements. "
                          "A confusing student question and a patient answer cannot establish conflicting patient facts.",
                "original_flag": deepcopy(original),
            })
        else:
            accepted.append(deepcopy(original))
    return accepted, observations


def separate_unavailable_information(flags: list[dict], unavailable: list[dict], turns: list[dict]):
    """Resolve a conflicting model classification without discarding ASR metadata.

    A patient's quoted admission of missing information does not establish an ASR
    failure. An explicitly unverified source turn remains excluded independently.
    Contradictions, case flags and other transcription findings remain blocking.
    """
    by_id = {turn["id"]: turn for turn in turns}
    blocking, observations = [], []
    for original in flags:
        flag = deepcopy(original)
        references = flag.get("evidence", [])
        only_unavailable = bool(references) and all(
            by_id.get(ref["turn_id"], {}).get("role") == "patient"
            and any(
                ref["turn_id"] == item["turn_id"]
                and (ref["quote"] in item["quote"] or item["quote"] in ref["quote"])
                for item in unavailable
            )
            for ref in references
        )
        if flag["reason"] == "unreliable_transcription" and only_unavailable:
            observations.append({
                "kind": "patient_information_unavailable",
                "reason": "The same patient quotations were classified as missing information and transcription failure. "
                "Missing patient information alone does not invalidate a reliable student inquiry. "
                "Explicitly unverified source turns remain excluded from evidence.",
                "original_flag": flag,
            })
        else:
            blocking.append(flag)
    return blocking, observations
