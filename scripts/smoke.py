"""End-to-end smoke test on MOCK data. Run before every merge:  python scripts/smoke.py
Green = the whole flow still works: create session -> talk -> gate -> patient -> end -> report -> progress.
Owner: integrator.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["MOCK"] = "1"
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "smoke.sqlite")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

# Keep the mock smoke test independent of any local shared-access configuration.
os.environ.pop("MEDLEARN_STUDENT_TOKENS", None)


def check(cond: bool, msg: str) -> None:
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        sys.exit(1)


def main() -> None:
    print("smoke test (MOCK=1)")
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 50000)) as c:
        check(c.get("/health").status_code == 200, "health")
        r = c.post("/sessions", json={"mode": "text"})
        check(r.status_code == 200 and "session_id" in r.json(), "create session")
        sid = r.json()["session_id"]

        r = c.post(f"/sessions/{sid}/text_turn", json={"text": "Do you smoke?"})
        check(r.status_code == 200 and r.json().get("patient_text"), "text turn returns patient text")

        r = c.post(f"/sessions/{sid}/recall", json={"topic": "chest pain"})
        check(r.status_code == 200 and "stage" in r.json(), "recall (gate)")

        check(c.post(f"/sessions/{sid}/turn", json={"text": "Any medication?"}).status_code == 200, "student turn")
        check(c.post(f"/sessions/{sid}/patient_turn", json={"text": "Nothing special."}).status_code == 200,
              "patient turn")
        check(c.post("/voice/token").status_code == 200, "voice token (mock)")
        check(c.post("/voice/latency", json={"session_id": sid, "turn_idx": 1, "ms": 900}).status_code == 200,
              "latency log")

        r = c.post(f"/sessions/{sid}/end", json={"diagnosis": "stable angina", "reflection": {"missed": "?"}})
        check(r.status_code == 200 and r.json().get("session_id") == sid, "end session -> report")

        r = c.get("/students/demo-student/progress")
        check(r.status_code == 200 and r.json()["sessions"] >= 1, "progress")
        check(c.post("/sessions/nope/text_turn", json={"text": "x"}).status_code == 404, "unknown session -> 404")
    print("GREEN")


if __name__ == "__main__":
    main()
