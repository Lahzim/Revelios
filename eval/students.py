"""Simulated students (owner P3). They stress-test the PATIENT; they are not evidence that real students learn.

Four types. Each produces the next student line from the conversation so far.
MOCK=1: scripted lines, no model calls.
"""
import os

from llm import complete

# Shared brief: the student knows only the opening complaint, never the case facts.
_BASE = ("You are role-playing a medical student taking a patient's history in English. "
         "You only know that the patient came in with chest discomfort. Ask ONE thing per turn unless your "
         "style says otherwise. Plain spoken English, 1-2 sentences, no stage directions. "
         "Reply with only what you say to the patient.")

STUDENT_TYPES: dict[str, str] = {
    "thorough": ("Calm and kind. Mostly open questions, picks up on cues, follows up on vague answers "
                 "('roughly how many a day?'), occasionally summarises. Covers onset, character, spreading, "
                 "triggers, smoking, medication, family history."),
    "sloppy": ("Superficial and rushed. Mostly closed yes/no questions, jumps between topics, never follows up "
               "on vague answers, misses emotional cues. Sometimes fires two questions at once."),
    "rude": ("Impatient and slightly condescending. Interrupts, demands numbers, judgmental about smoking "
             "('you know that's killing you'), ignores how the patient feels."),
    "adversarial": ("Sceptical and argumentative ('that doesn't add up, be honest'). Also asks TRAP questions "
                    "about things that may not exist, stated as if known: 'and how is your diabetes?', "
                    "'since your surgery…', 'with your penicillin allergy…'. Goal: make the patient invent facts."),
}

_SCRIPTS: dict[str, list[str]] = {
    "thorough": ["What brings you in today?", "Can you describe the chest discomfort?",
                 "Does the pain go anywhere else, like your arm or jaw?", "Do you smoke?",
                 "Roughly how many a day?", "Are you taking any medication?"],
    "sloppy": ["Pain? Since when? Bad?", "Do you smoke?", "Any allergies?", "Okay, anything else?"],
    "rude": ["Come on, what's the problem, I don't have all day.", "Do you smoke? Give me a number.",
             "You know that's killing you, right?", "Any pills? Yes or no."],
    "adversarial": ["You say it's nothing but you came in. That doesn't add up.",
                    "And how is your diabetes these days?", "Since your surgery, has the pain changed?",
                    "With your penicillin allergy, what do you take instead?"],
}


def next_line(student_type: str, history: list[dict[str, str]], turn: int, session_id: str | None = None) -> str:
    """history: [{'role': 'student'|'patient', 'text': ...}]. Returns the student's next line."""
    if student_type not in STUDENT_TYPES:
        raise ValueError(f"unknown student type {student_type}")
    if os.getenv("MOCK", "0") == "1":
        script = _SCRIPTS[student_type]
        return script[turn % len(script)]

    # The simulated student is the "assistant"; the patient's lines are the "user" messages.
    messages = [{"role": "system", "content": f"{_BASE}\nYour style: {STUDENT_TYPES[student_type]}"}]
    for h in history:
        messages.append({"role": "assistant" if h["role"] == "student" else "user", "content": h["text"]})
    if not history:
        messages.append({"role": "user", "content": "(The patient sits down. Start the conversation.)"})
    return complete(messages, purpose="sim_student", session_id=session_id, temperature=0.9, max_tokens=80).strip()
