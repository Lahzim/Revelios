"""Run the local assessment viewer with python -m web.assessment_demo."""

import argparse
from html import escape
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from grader.assessment import Card, Findings, validate

OPENING = Card(
    scope="Opening and agenda",
    observable="Invite the patient's own account.",
    applicability="Start of the interview",
    abstain_when="Opening is missing.",
    allow_na=False,
    anchors=["No invitation", "Narrow invitation", "Open invitation"],
    source_ids=["illustrative"],
)
RESPONSE = Card(
    scope="Response to a patient cue",
    observable="Acknowledge the cue and invite elaboration.",
    applicability="The patient offers a cue",
    abstain_when="The cue cannot be heard.",
    allow_na=False,
    anchors=["No response", "Acknowledges cue", "Acknowledges and explores cue"],
    source_ids=["illustrative"],
)


def example(card, score, rationale, turn, quote, flag=None):
    return card, score, rationale, turn, quote, flag


# Each proposal is validated independently against its single illustrative card.
CASES = {
    "opening": (
        "An open invitation",
        [
            ("student", "Where would you like to start?"),
            ("patient", "I'd like to explain it in my own words."),
            ("student", "Of course. What would you like me to understand first?"),
            ("patient", "Thanks for giving me a moment."),
        ],
        [
            example(
                OPENING, 2, "The student lets the patient choose where to begin.", 1, "Where would you like to start?"
            ),
            example(
                RESPONSE,
                2,
                "The follow-up gives the patient room to explain.",
                3,
                "Of course. What would you like me to understand first?",
            ),
        ],
    ),
    "hesitation": (
        "A hesitant patient",
        [
            ("student", "What would you like to talk about today?"),
            ("patient", "I'm not sure where to start."),
            ("student", "Take your time. What's on your mind?"),
        ],
        [
            example(
                OPENING, 2, "The opening invites the patient's agenda.", 1, "What would you like to talk about today?"
            ),
            example(
                RESPONSE,
                2,
                "This proposal claims the student acknowledged the hesitation.",
                2,
                "I'm not sure where to start.",
            ),
        ],
    ),
    "audio": (
        "An inaudible reply",
        [
            ("student", "What would you like to discuss?"),
            ("patient", "[inaudible]"),
            ("student", "I missed that. Could you say it again?"),
        ],
        [
            example(OPENING, 2, "The student invites the patient's account.", 1, "What would you like to discuss?"),
            example(
                RESPONSE,
                None,
                "The recording does not establish what cue the student heard.",
                2,
                "[inaudible]",
                "unreliable_transcription",
            ),
        ],
    ),
}


def inspect_case(turns, proposal):
    card, score, rationale, turn, quote, flag = proposal
    citation = {"turn_id": turn, "quote": quote}
    findings = Findings.model_validate(
        {
            "criteria": {
                "item": {
                    "status": "unable_to_assess" if score is None else "rated",
                    "score": score,
                    "question_turn_id": None,
                    "evidence": [citation],
                    "rationale": rationale,
                }
            },
            "integrity_flags": [{"reason": flag, "affected": ["item"], "evidence": [citation]}] if flag else [],
            "actions": [],
            "strengths": [],
        }
    )
    try:
        validate(findings, SimpleNamespace(criteria={"item": card}), turns)
    except ValueError as error:
        return "Rejected", {
            "missing student evidence": "The quotation belongs to the patient. A learner rating needs student evidence."
        }.get(str(error), str(error))
    if flag:
        return "Abstention accepted", "The proposal leaves the score empty because the transcript is unreliable."
    return (
        "Accepted",
        "The quoted words match the cited student turn and the proposed rating passes the evidence checks.",
    )


def render(case, index):
    title, conversation, proposals = CASES[case]
    turns = [{"id": i, "role": role, "text": text} for i, (role, text) in enumerate(conversation, 1)]
    card, score, rationale, cited, quote, _ = proposals[index]
    verdict, explanation = inspect_case(turns, proposals[index])
    nav = "".join(
        f'<a href="?case={key}" aria-current="{str(key == case).lower()}">{escape(value[0])}</a>'
        for key, value in CASES.items()
    )
    tabs = "".join(
        f'<a href="?case={case}&amp;item={i}" aria-current="{str(i == index).lower()}">{p[0].scope}</a>'
        for i, p in enumerate(proposals)
    )
    transcript = ""
    for t in turns:
        selected = t["id"] == cited
        words = escape(t["text"])
        if selected:
            words = words.replace(escape(quote), f"<mark>{escape(quote)}</mark>", 1)
        transcript += f"<li><small>{t['role'].title()} &middot; Turn {t['id']}</small><p>{words}</p></li>"
    anchor = "Abstain" if score is None else f"{score} / 2 &middot; {escape(card.anchors[score])}"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)} | Bedside assessment</title><link rel="stylesheet" href="/style.css">
<header><strong>Bedside</strong> / Assessment lab</header><main><h1>Interview assessment</h1>
<p>Synthetic conversations with hand-written ratings. Each selection runs the Python evidence validator locally.</p>
<nav aria-label="Conversations">{nav}</nav><div class="grid"><section><small>Conversation</small>
<h2>{escape(title)}</h2><ol>{transcript}</ol></section><section><small>Assessment</small>
<h2>Inspect a criterion</h2><nav aria-label="Criteria">{tabs}</nav><h3>Observable behavior</h3><p>{escape(card.observable)}</p>
<h3>Proposed rating</h3><b>{anchor}</b><p>{escape(rationale)}</p><h3>Cited evidence &middot; Turn {cited}</h3>
<blockquote>{escape(quote)}</blockquote><aside><strong>{verdict}</strong><p>{escape(explanation)}</p></aside>
</section></div></main></html>"""


def app(environ, start_response):
    path = environ["PATH_INFO"]
    params = parse_qs(environ["QUERY_STRING"])
    case = params.get("case", ["opening"])[0]
    item = params.get("item", ["0"])[0]
    if path == "/style.css":
        data = Path(__file__).with_name("assessment.css").read_bytes()
        status, mime = "200 OK", "text/css"
    elif path == "/" and case in CASES and item in {"0", "1"}:
        data = render(case, int(item)).encode()
        status, mime = "200 OK", "text/html"
    else:
        data, status, mime = b"Unknown selection", "404 Not Found", "text/plain"
    start_response(status, [("Content-Type", mime + "; charset=utf-8")])
    return [data]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    with make_server("127.0.0.1", parser.parse_args().port, app) as server:
        server.serve_forever()
