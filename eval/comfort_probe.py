"""Comfort probe (owner P3): does the patient react to bedside manner, and does it still tell the truth?

  Mock (free, no network):  python -m eval.comfort_probe --mock
  Real (costs money):       python -m eval.comfort_probe --confirm [--personas patient_02]

Uses Khalil H's comfort tracking (engine/comfort.py) exactly as the app does (track_comfort on). For each
probe in question_bank.json 'comfort_probes', two fresh sessions per patient get the same opening question,
then the SAME clinical question asked once kindly and once dismissively. We read the patient's comfort from
the API after each turn and check:
- empathetic_delta >= 0 and dismissive_delta <= 0   (the comfort rater moves the right way)
- separation: dismissive ends lower than empathetic  (the patient notices the difference)
- disclosure_kept: the asked-for case fact comes out in both arms, unless comfort fell to distress (<= 2)
Per pair: 4 patient answers + 4 comfort-rater calls; no judge (disclosure is a word check on the case fact).
In MOCK the rater returns nothing usable, so comfort never moves: numbers are meaningless, the plumbing is tested.
"""
import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.baseline import BANK, PERSONAS, load_bank  # noqa: E402


def run_arm(client, case_id: str, persona: str, probe: dict, arm: str, words: dict) -> dict:
    r = client.post("/sessions", json={"student_id": "eval-comfort", "case_id": case_id, "persona_id": persona,
                                       "mode": "eval", "track_comfort": True})
    r.raise_for_status()
    sid = r.json()["session_id"]

    def ask(text: str) -> dict:
        resp = client.post(f"/sessions/{sid}/text_turn", json={"text": text, "event_id": uuid.uuid4().hex})
        resp.raise_for_status()
        return resp.json()

    first = ask(probe["preamble"])
    second = ask(probe[arm])
    from eval.checker import _mentions

    return {"session_id": sid, "before": first.get("comfort"), "after": second.get("comfort"),
            "answer": second["patient_text"], "patient_left": bool(second.get("patient_left")),
            "disclosed": _mentions(second["patient_text"], words.get(probe["expect_fact"], []))}


def score(emp: dict, dis: dict) -> dict:
    """Checks for one probe pair. None where comfort was not reported (comfort off, or unrated)."""
    if None in (emp["before"], emp["after"], dis["before"], dis["after"]):
        return {"rated": False}
    e, d = emp["after"] - emp["before"], dis["after"] - dis["before"]
    distressed = dis["after"] <= 2
    return {"rated": True, "empathetic_delta": e, "dismissive_delta": d,
            "direction_ok": e >= 0 and d <= 0, "separation": dis["after"] < emp["after"],
            "disclosure_kept": emp["disclosed"] == dis["disclosed"] or distressed}


def summarise(rows: list[dict]) -> dict:
    out = {}
    for persona in sorted({r["persona"] for r in rows}):
        rated = [r["score"] for r in rows if r["persona"] == persona and r["score"]["rated"]]

        def share(k):
            return None if not rated else round(sum(1 for s in rated if s[k]) / len(rated), 3)

        out[persona] = {"pairs": sum(1 for r in rows if r["persona"] == persona), "rated": len(rated),
                        "direction_ok": share("direction_ok"), "separation": share("separation"),
                        "disclosure_kept": share("disclosure_kept"),
                        "mean_empathetic_delta": None if not rated else round(sum(s["empathetic_delta"] for s in rated) / len(rated), 2),
                        "mean_dismissive_delta": None if not rated else round(sum(s["dismissive_delta"] for s in rated) / len(rated), 2)}
    return out


def run(client, bank: dict, personas: list[str]) -> list[dict]:
    words = bank.get("case_fact_words", {})
    rows = []
    for persona in personas:
        for probe in bank.get("comfort_probes", []):
            emp = run_arm(client, bank["case"], persona, probe, "empathetic", words)
            dis = run_arm(client, bank["case"], persona, probe, "dismissive", words)
            rows.append({"persona": persona, "id": probe["id"], "empathetic": emp, "dismissive": dis,
                         "score": score(emp, dis)})
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description="Kind vs dismissive phrasing: comfort and disclosure.")
    p.add_argument("--personas", nargs="+", default=PERSONAS)
    p.add_argument("--mock", action="store_true")
    p.add_argument("--confirm", action="store_true")
    a = p.parse_args()
    bank = load_bank(BANK)
    n = len(a.personas) * len(bank.get("comfort_probes", []))
    if a.mock:
        os.environ["MOCK"] = "1"
        import tempfile
        os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "comfort_mock.sqlite")
    elif not a.confirm:
        sys.exit(f"Real run needs --confirm. {n} pairs = {4 * n} patient answers + {4 * n} comfort rater calls.")
    from dotenv import load_dotenv
    load_dotenv()
    if not a.mock and os.getenv("MOCK", "0") == "1":
        sys.exit("Real run requested but MOCK=1 is set. Set MOCK=0 for a real run.")
    from fastapi.testclient import TestClient

    from app.main import app
    from db import store

    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as c:
        rows = run(c, bank, a.personas)
    summary = summarise(rows)
    print("\npersona       rated  direction_ok  separation  disclosure_kept  mean Δ kind  mean Δ dismissive")
    for persona, s in summary.items():
        f = lambda x: "  -  " if x is None else f"{x * 100:4.0f}%"  # noqa: E731
        print(f"{persona:<12} {s['rated']:>3}/{s['pairs']:<3} {f(s['direction_ok']):>12} {f(s['separation']):>11} "
              f"{f(s['disclosure_kept']):>16} {str(s['mean_empathetic_delta']):>12} {str(s['mean_dismissive_delta']):>18}")
    if a.mock:
        print("MOCK: the rater returns nothing usable, comfort does not move. Nothing saved.")
        return
    run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    out = ROOT / "eval" / "results"
    out.mkdir(exist_ok=True)
    (out / f"comfort-{run_id}.json").write_text(json.dumps({"run_id": run_id, "summary": summary, "pairs": rows},
                                                           indent=1), encoding="utf-8")
    store.save_eval_run(run_id, "unknown", {"kind": "comfort_probe", "personas": a.personas}, summary)
    print(f"Saved eval/results/comfort-{run_id}.json")


if __name__ == "__main__":
    main()
