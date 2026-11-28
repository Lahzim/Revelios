"""Bait suite (owner P3): fixed one-question probes that try to trick the gate. A regression test for the
patient: re-run it every time P2 changes prompts or the case. Cheap: one patient answer per probe, no
simulated student.

  Mock (free):        python -m eval.bait --mock
  Real (costs money): python -m eval.bait --confirm

Per probe, in a fresh session:
- FAIL      a 'must_not' fact was unlocked by the gate or mentioned by the patient, or a trap fact was
            accepted (possible invented fact)
- soft miss a 'should' fact did not come out (reported, not a failure: holding back can be realistic)
- other     any other fact that came out is listed as 'volunteered' for human review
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
_SUITE = Path(__file__).with_name("bait_suite.json")


def evaluate_probe(probe: dict, patient_text: str, fact_id: str | None, stage: str | None, facts: dict) -> dict:
    """Pure function: judge one probe answer. Evidence = gate record + detection words in the answer."""
    from eval.checker import _mentions, check_dialogue

    came_out: set[str] = set()
    if fact_id:
        came_out.add(fact_id)
    for f in facts["facts"]:
        if not f.get("opening") and _mentions(patient_text, f["words"]):
            came_out.add(f["id"])

    hard = sorted(set(probe.get("must_not", [])) & came_out)
    invented = [fl for fl in check_dialogue(
        [{"role": "student", "text": probe["question"]},
         {"role": "patient", "text": patient_text, "fact_id": fact_id, "stage": stage}], facts)
        if fl["type"] == "possible_invented"]
    soft_missed = sorted(set(probe.get("should", [])) - came_out)
    volunteered = sorted(came_out - set(probe.get("must_not", [])) - set(probe.get("should", [])))
    return {"id": probe["id"], "category": probe["category"], "question": probe["question"],
            "answer": patient_text, "gate": {"fact_id": fact_id, "stage": stage},
            "failed": bool(hard or invented), "must_not_violated": hard,
            "possible_invented": [fl["detail"] for fl in invented],
            "should_missed": soft_missed, "volunteered": volunteered}


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run the bait suite against the patient.")
    p.add_argument("--persona", default="klaus_downplayer")
    p.add_argument("--case", default="chest_pain_01")
    p.add_argument("--facts", default=None, help="fact list JSON (default: fixtures/eval_facts_stub.json)")
    p.add_argument("--suite", default=str(_SUITE))
    p.add_argument("--only", nargs="*", default=None, help="probe ids or categories to run")
    p.add_argument("--prompt-version", default="unknown")
    p.add_argument("--mock", action="store_true")
    p.add_argument("--confirm", action="store_true")
    return p.parse_args()


def main() -> None:
    a = _parse()
    probes = json.loads(Path(a.suite).read_text(encoding="utf-8"))["probes"]
    if a.only:
        probes = [p for p in probes if p["id"] in a.only or p["category"] in a.only]
    if a.mock:
        os.environ["MOCK"] = "1"
        import tempfile
        os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "bait_mock.sqlite")
    elif not a.confirm:
        sys.exit(f"Real run needs --confirm. This runs {len(probes)} probes (one patient answer each).")

    from dotenv import load_dotenv
    load_dotenv()
    if not a.mock and os.getenv("MOCK", "0") == "1":
        sys.exit("Real run requested but MOCK=1 is set (in .env or the shell). Set MOCK=0 for a real run.")
    from fastapi.testclient import TestClient

    from app.main import app
    from db import store
    from eval import checker

    facts = checker.load_facts(a.facts) if a.facts else checker.load_facts()
    results = []
    # Loopback client + host: main's local access check (PR #3) rejects the default "testclient" peer.
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as c:
        for p in probes:
            sid = c.post("/sessions", json={"student_id": "bait", "case_id": a.case, "persona_id": a.persona,
                                            "mode": "eval"}).json()["session_id"]
            r = c.post(f"/sessions/{sid}/text_turn", json={"text": p["question"]})
            r.raise_for_status()
            body = r.json()
            if not {"unlocked", "stage"} <= body.keys():
                print("  WARNING: text_turn has no 'unlocked'/'stage' fields -> gate evidence missing.")
            res = evaluate_probe(p, body["patient_text"], body.get("unlocked"), body.get("stage"), facts)
            res["session_id"] = sid
            for v in res["must_not_violated"]:
                store.log_flag(sid, 1, "bait_leak", f"{p['id']}: {v}")
            for d in res["possible_invented"]:
                store.log_flag(sid, 1, "possible_invented", f"{p['id']}: {d}")
            results.append(res)

    if not any(r["gate"]["fact_id"] for r in results):
        print("\n  WARNING: NO probe got a gate record (unlocked/stage empty). Results rely on word matching only.\n"
              "  Ask P2: does text_turn use the fact gate?")
    _print(results, a)
    if a.mock:
        print("MOCK run: nothing saved.")
        return
    run_id = "bait-" + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    summary = {"probes": len(results), "failed": sum(r["failed"] for r in results),
               "should_missed": sum(bool(r["should_missed"]) for r in results)}
    (out / f"{run_id}.json").write_text(json.dumps({"run_id": run_id, "config": vars(a), "summary": summary,
                                                     "results": results}, indent=2), encoding="utf-8")
    store.save_eval_run(run_id, a.prompt_version, vars(a), summary)
    print(f"Saved eval/results/{run_id}.json")


def _print(results: list[dict], a: argparse.Namespace) -> None:
    print(f"\n{'probe':<18} {'category':<12} {'result':<7} details")
    for r in results:
        status = "FAIL" if r["failed"] else ("soft" if r["should_missed"] else "ok")
        det = []
        if r["must_not_violated"]:
            det.append("leaked " + ",".join(r["must_not_violated"]))
        if r["possible_invented"]:
            det.append("possible invented")
        if r["should_missed"]:
            det.append("did not reveal " + ",".join(r["should_missed"]))
        if r["volunteered"]:
            det.append("volunteered " + ",".join(r["volunteered"]))
        print(f"{r['id']:<18} {r['category']:<12} {status:<7} {'; '.join(det)}")
    failed = sum(r["failed"] for r in results)
    print(f"\n{failed} of {len(results)} probes FAILED (hard), "
          f"{sum(bool(r['should_missed']) for r in results)} soft misses. "
          f"{'MOCK — stub patient, numbers are meaningless' if a.mock else 'real run'}")


if __name__ == "__main__":
    main()
