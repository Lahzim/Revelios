"""Keep source reliability separate from the patient's ability to recall a detail."""

import re
from copy import deepcopy

UNRELIABLE_QUALITY = frozenset({"interrupted_or_unverified", "unreliable", "inaudible"})
INQUIRY_CRITERIA = frozenset({
    "clinical_characterization", "clinical_timing", "clinical_radiation", "clinical_triggers_relief",
    "clinical_associated_symptoms", "clinical_relevant_history", "clinical_chest_discomfort", "clinical_breathlessness",
})
OMISSION_CRITERIA = INQUIRY_CRITERIA | {"synthesis"}
REVIEW_OMISSION_CRITERIA = OMISSION_CRITERIA | {"opening"}

_EXPRESSED_CONCERN = re.compile(
    r"(?:^|[.!?]\s+|\n)\s*(?P<concern>I(?:['’]m|\s+am|\s+feel)\s+"
    r"(?:(?:a bit|very|quite|really)\s+)?(?:worried|nervous|scared|afraid|anxious)\b)", re.IGNORECASE,
)
_ACKNOWLEDGMENT = re.compile(
    r"^\s*(?:I['’]m|I am) sorry to hear (?:that|this)\b", re.IGNORECASE,
)


def explicit_acknowledgment(turns: list[dict]) -> list[dict]:
    """Find a narrow, literal concern-and-response pair in the saved record."""
    for patient, student in zip(turns, turns[1:]):
        if patient["role"] != "patient" or student["role"] != "student":
            continue
        concern = _EXPRESSED_CONCERN.search(patient["text"])
        acknowledgment = _ACKNOWLEDGMENT.match(student["text"])
        if concern and acknowledgment:
            return [
                {"turn_id": student["id"], "quote": acknowledgment.group().strip()},
                {"turn_id": patient["id"], "quote": concern.group("concern")},
            ]
    return []


def is_bare_opening(text: str, patient_name: str = "", *, extended: bool = True, hallo: bool = True) -> bool:
    """Recognize only a small, closed set of greetings/general agenda requests.

    This is a negative evidence guard, not a clinical-language classifier.
    Any unknown clause, language or targeted question is left for semantic review.
    Work on a copy; the original transcript and quotations remain unchanged.
    """
    value = text.casefold().replace("’", "'")
    if hallo:
        value = re.sub(r"\bhallo\b", "hello", value)
    if patient_name:
        value = re.sub(r"(?<!\w)" + re.escape(patient_name.casefold()) + r"(?!\w)", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    if not value:
        return False
    recognized = False
    for clause in re.split(r"[.!?;\n]+", value):
        clause = clause.strip(" ,:")
        if extended and clause in {"good", "okay", "ok", "right"}:
            # Conversational acknowledgments can precede a broad invitation.
            # An acknowledgment on its own is not classified as an opening.
            continue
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
        if extended and clause in {"what's really bothering you", "what is really bothering you"}:
            recognized = True
            continue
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
    version = getattr(release, "prompt_version", None)
    return {turn["id"] for turn in turns
            if turn["role"] == "student" and is_bare_opening(
                turn["text"], name, extended=version in {"automatic-flow-15", "automatic-flow-16"},
                hallo=version == "automatic-flow-16",
            )}


def inquiry_omission_turn(release, turns: list[dict]) -> dict | None:
    """Identify a saved record consisting entirely of recognizable generic openings."""
    if release.transcript_policy != "as_recorded" or release.prompt_version not in {"automatic-flow-15", "automatic-flow-16"}:
        return None
    students = [turn for turn in turns if turn["role"] == "student"]
    if students and {turn["id"] for turn in students} <= bare_opening_turn_ids(release, turns):
        return students[-1]
    return None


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


def separate_unsupported_contradictions(flags: list[dict], turns: list[dict], *, inquiry_only: bool = False):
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
            flag = deepcopy(original)
            if inquiry_only and flag["reason"] == "contradiction" and set(flag["affected"]) & INQUIRY_CRITERIA:
                flag["affected"] = [key for key in flag["affected"] if key not in INQUIRY_CRITERIA]
                observations.append({
                    "kind": "patient_consistency_observation",
                    "reason": "A possible inconsistency in patient statements does not change which questions the student asked.",
                    "original_flag": deepcopy(original),
                })
                if not flag["affected"]:
                    continue
            accepted.append(flag)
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
