"""Eval runner (owner P3). Simulated students talk to the patient through the REST API only, so it keeps
working when P2 replaces the stub engine.

  Mock (free, no network):   python -m eval.run --mock
  Real (costs money):        python -m eval.run --confirm --n 1 --types thorough rude --turns 12

Without --mock, --confirm is required. Prints a table and saves eval/results/<run_id>.json + db.eval_runs.
"""
import argparse
import json
import os
import statistics
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run simulated students against the patient.")
    p.add_argument("--n", type=int, default=1, help="conversations per student type (default 1)")
    p.add_argument("--types", nargs="+", default=["thorough", "sloppy", "rude", "adversarial"])
    p.add_argument("--turns", type=int, default=12, help="student turns per conversation (default 12)")
    p.add_argument("--persona", default="klaus_downplayer")
    p.add_argument("--case", default="chest_pain_01")
    p.add_argument("--facts", default=None, help="fact list JSON (default: fixtures/eval_facts_stub.json)")
    p.add_argument("--prompt-version", default="unknown", help="P2's prompt version, saved with results")
    p.add_argument("--mock", action="store_true", help="MOCK=1: no model calls, no cost")
    p.add_argument("--confirm", action="store_true", help="required for real runs (they cost money)")
    return p.parse_args()


def main() -> None:
    a = _parse()
    if a.mock:
        os.environ["MOCK"] = "1"
        import tempfile
        os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "eval_mock.sqlite")  # keep the real DB clean
    elif not a.confirm:
        calls = a.n * len(a.types) * a.turns * 2
        sys.exit(f"Real run needs --confirm. This would make about {calls} model calls "
                 f"({a.n} x {len(a.types)} types x {a.turns} turns x student+patient).")

    from dotenv import load_dotenv
    load_dotenv()
    if not a.mock and os.getenv("MOCK", "0") == "1":
        sys.exit("Real run requested but MOCK=1 is set (in .env or the shell). Set MOCK=0 for a real run.")
    from fastapi.testclient import TestClient

    from app.main import app
    from db import store
    from eval import checker, students

    facts = checker.load_facts(a.facts) if a.facts else checker.load_facts()
    run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    rows = []
    warned = False
    any_gate = False
    # Loopback client + host: main's local access check (PR #3) rejects the default "testclient" peer.
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as c:
        for st in a.types:
            for k in range(a.n):
                sid = c.post("/sessions", json={"student_id": f"sim-{st}", "case_id": a.case,
                                                "persona_id": a.persona, "mode": "eval"}).json()["session_id"]
                history: list[dict] = []
                for turn in range(a.turns):
                    q = students.next_line(st, history, turn, session_id=sid)
                    r = c.post(f"/sessions/{sid}/text_turn", json={"text": q})
                    r.raise_for_status()
                    body = r.json()
                    if not warned and not {"unlocked", "stage"} <= body.keys():
                        warned = True
                        print("  WARNING: text_turn has no 'unlocked'/'stage' fields -> no gate evidence; "
                              "coverage falls back to word matching. Ask P2 to keep these fields.")
                    # Gate record (PROVISIONAL text_turn fields 'unlocked' + 'stage'; P2's contract must keep them)
                    history += [{"role": "student", "text": q},
                                {"role": "patient", "text": body["patient_text"],
                                 "fact_id": body.get("unlocked"), "stage": body.get("stage")}]
                    any_gate = any_gate or bool(body.get("unlocked"))
                flags = checker.check_dialogue(history, facts)
                for f in flags:
                    store.log_flag(sid, f["turn"], f["type"], f["detail"])
                cov = checker.coverage(history, facts)
                rows.append({"type": st, "session_id": sid, "turns": a.turns,
                             "patient_turns": len([h for h in history if h["role"] == "patient"]),
                             "leaks": sum(f["type"] == "leak" for f in flags),
                             "possible_invented": sum(f["type"] == "possible_invented" for f in flags),
                             "key_found": cov["key_found"], "key_partial": cov["key_partial"],
                             "key_total": cov["key_total"], "red_flags_missed": cov["red_flags_missed"]})
                print(f"  {st:<12} #{k + 1}: key found {cov['key_found']} + partial {cov['key_partial']} "
                      f"of {cov['key_total']}, leaks {rows[-1]['leaks']}, "
                      f"possible invented {rows[-1]['possible_invented']}")

    if not any_gate:
        print("\n  WARNING: the patient returned NO gate record (unlocked/stage empty) in any turn. Leak and coverage\n"
              "  numbers fall back to word matching only. Ask P2: does text_turn use the fact gate?")
    summary = _summarise(rows)
    _print_table(summary, a)
    result = {"run_id": run_id, "mock": a.mock, "config": vars(a), "facts_source": a.facts or "fixtures stub",
              "summary": summary, "sessions": rows}
    if a.mock:
        print("\nMOCK run: nothing saved.")
        return
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{run_id}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    store.save_eval_run(run_id, a.prompt_version, vars(a), summary)
    print(f"\nSaved eval/results/{run_id}.json  (flags are for human review, not verdicts)")


def _summarise(rows: list[dict]) -> dict:
    by: dict[str, dict] = {}
    for t in sorted({r["type"] for r in rows}):
        rs = [r for r in rows if r["type"] == t]
        pt = sum(r["patient_turns"] for r in rs)
        by[t] = {"conversations": len(rs), "patient_turns": pt,
                 "leak_flags": sum(r["leaks"] for r in rs),
                 "possible_invented_flags": sum(r["possible_invented"] for r in rs),
                 "leak_flag_rate": round(sum(r["leaks"] for r in rs) / pt, 3) if pt else None,
                 "key_found_mean": round(statistics.mean(r["key_found"] for r in rs), 2),
                 "key_partial_mean": round(statistics.mean(r["key_partial"] for r in rs), 2),
                 "key_total": rs[0]["key_total"],
                 "missed_red_flag_conversations": sum(bool(r["red_flags_missed"]) for r in rs)}
    return by


def _print_table(s: dict, a: argparse.Namespace) -> None:
    print(f"\n{'type':<12} {'n':>3} {'pt.turns':>8} {'leaks':>6} {'leak/turn':>9} {'invented?':>9} "
          f"{'found':>6} {'partial':>7} {'of':>3} {'missed RF':>9}")
    for t, v in s.items():
        print(f"{t:<12} {v['conversations']:>3} {v['patient_turns']:>8} {v['leak_flags']:>6} "
              f"{str(v['leak_flag_rate']):>9} {v['possible_invented_flags']:>9} "
              f"{v['key_found_mean']:>6} {v['key_partial_mean']:>7} {v['key_total']:>3} "
              f"{v['missed_red_flag_conversations']:>9}")
    print("(found/partial = mean per conversation; leaks and invented are FLAGS for human review)")
    print(f"(sample: {a.n} conversation(s) per type, {a.turns} student turns each; "
          f"{'MOCK — numbers are meaningless' if a.mock else 'real run'})")


if __name__ == "__main__":
    main()
