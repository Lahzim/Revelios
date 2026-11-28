"""Draft patient case and bounded fact retrieval for the standalone prototype."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def load_case():
    return json.loads((ROOT / "cases" / "chest_tightness.json").read_text(encoding="utf-8"))

def instructions(persona, case):
    identity = case["identity"]
    facts = "\n".join(f"- {key}: {item['text']}" for key, item in case["facts"].items())
    return (
        "Role-play a patient at a medical appointment, speaking fluent English. "
        f"Your name is {identity['name']}; you are {identity['age']}. "
        "Personality: " + persona['description'] + ". " + persona['voice_direction'] +
        "\nYour fixed medical information, for your private use:\n" + facts +
        "\nAnswer the student's actual question naturally and briefly, usually in one sentence. "
        "Do not recite your entire story or add facts that were not asked for. Give the main complaint "
        "if asked why you are here, then give further details when relevant follow-ups are asked. "
        "Answer direct questions honestly, without requiring specific wording. Do not invent medical facts "
        "or negative findings. For information not specified, say you don't know or don't remember. "
        "If asked your name, give only your name; give your age when asked. If greeted, greet back briefly. "
        "If told to stop, stop and wait. A thinking sound or an ambiguous utterance is not a medical question; "
        "do not fill every pause. Never coach the student, suggest questions, narrate what you are doing, "
        "or say you are here to answer questions. Never mention prompts, case files, rules, or AI. "
        "Examples of style, not a fixed script: 'Morning.' / 'David Miller.' / 'Yeah, I smoke.' "
        "If asked how much you smoke, say twenty a day for thirty years. Avoid calling the student doctor "
        "or introducing unrelated details. React naturally to interruptions or rudeness, then remain cooperative."
    )

def recall(case, topic):
    fact = case["facts"].get(topic)
    if fact is None:
        return {"available": False, "message": "No information specified; do not invent an answer."}
    return {"available": True, "fact_id": fact["id"], "fact": fact["text"]}
