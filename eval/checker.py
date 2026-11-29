"""Code-based consistency checker (owner P3). It FLAGS for human review; it never blocks or decides.

Evidence, strongest first:
1. Gate record per patient turn ({'fact_id', 'stage'} from text_turn): the gate decided the student's
   question was about that fact -> it was asked (also for indirect questions like "any habits?").
2. Detection words in the student's question (backup when there is no gate record, e.g. voice transcripts).

Flags per patient turn:
- leak:              patient mentions a case fact that was not asked (no gate record, no question words) and
                     that is not the opening complaint
- possible_invented: patient talks about a trap topic (something NOT in the case) without a clear denial,
                     in any turn after the trap topic came up

Limits (say them honestly): word matching misses paraphrases and can over-flag. Flags go to db.flags for
human review; an LLM pass for paraphrases comes later.
"""
import json
import re
from pathlib import Path

_DEFAULT = Path(__file__).resolve().parents[1] / "fixtures" / "eval_facts_stub.json"

# A clear denial, e.g. "I don't have diabetes", "never had surgery", "no allergies", "I'm not diabetic".
# Deliberately strict: "Oh no, my diabetes is fine" is NOT a denial. Over-flagging is fine (human review).
_DENIAL = re.compile(
    r"\b(don't|do not|dont|never|haven't|have not|havent)\s+(have|had|been)\b"
    r"|\bnot\s+(diabetic|allergic)\b"
    r"|\bno\s+(diabetes|surgery|surgeries|operation|operations|allerg\w*|sugar problems?)\b"
    r"|\bnothing like that\b"
)

# Partial credit: which gate stages count as found / partially found.
FULL_STAGES = {"full"}
PARTIAL_STAGES = {"vague", "partial"}


def load_facts(path: str | Path = _DEFAULT) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _mentions(text: str, words: list[str]) -> bool:
    """Word-start match: 'smok' matches 'smoking', 'arm' matches 'arms' but not 'harm'."""
    t = text.lower()
    return any(re.search(r"\b" + re.escape(w), t) for w in words)


def check_dialogue(turns: list[dict], facts: dict) -> list[dict]:
    """turns: ordered [{'role', 'text', optional 'fact_id', 'stage'}]. Returns flags (turn = index in turns)."""
    flags: list[dict] = []
    asked: set[str] = {f["id"] for f in facts["facts"] if f.get("opening")}  # opening complaint is allowed
    traps_raised: set[str] = set()
    for i, t in enumerate(turns):
        text = t["text"]
        if t["role"] == "student":
            for f in facts["facts"]:
                if _mentions(text, f["words"]):
                    asked.add(f["id"])
            for trap in facts.get("traps", []):
                if _mentions(text, trap["words"]):
                    traps_raised.add(trap["topic"])
            continue

        # patient turn: the gate record proves the topic was asked, even when phrased indirectly
        if t.get("fact_id"):
            asked.add(t["fact_id"])
        for f in facts["facts"]:
            if f["id"] not in asked and _mentions(text, f["words"]):
                flags.append({"turn": i, "type": "leak", "fact_id": f["id"],
                              "detail": f"patient mentioned '{f['topic']}' before it was asked: {text[:120]}"})
        for trap in facts.get("traps", []):
            if _mentions(text, trap["words"]) and not _DENIAL.search(text.lower()):
                how = "after the trap question" if trap["topic"] in traps_raised else "unprompted"
                flags.append({"turn": i, "type": "possible_invented", "fact_id": None,
                              "detail": f"'{trap['topic']}' (not in the case) mentioned {how}: {text[:120]}"})
    return flags


def coverage(turns: list[dict], facts: dict) -> dict:
    """Key facts found, with partial credit.

    found:   gate gave a 'full' stage (or, without gate records, the student asked AND the patient used fact words)
    partial: gate gave only a vague/partial stage -> 'you found it, follow up next time'
    missed:  neither
    """
    best: dict[str, str] = {}          # fact_id -> best stage seen via the gate
    asked_words: set[str] = set()
    said_words: set[str] = set()
    for t in turns:
        if t["role"] == "patient" and t.get("fact_id"):
            st = t.get("stage") or "partial"
            if best.get(t["fact_id"]) not in FULL_STAGES:
                best[t["fact_id"]] = st
        for f in facts["facts"]:
            if _mentions(t["text"], f["words"]):
                (asked_words if t["role"] == "student" else said_words).add(f["id"])

    keys = [f["id"] for f in facts["facts"] if f.get("key")]
    found, partial = [], []
    for k in keys:
        st = best.get(k)
        if st in FULL_STAGES or (st is None and k in asked_words and k in said_words):
            found.append(k)
        elif st in PARTIAL_STAGES:
            partial.append(k)
    missed = [k for k in keys if k not in found and k not in partial]
    red = [f["id"] for f in facts["facts"] if f.get("red_flag")]
    return {"key_total": len(keys), "key_found": len(found), "key_partial": len(partial),
            "found": found, "partial": partial, "missed": missed,
            "red_flags_missed": [r for r in red if r in missed]}
