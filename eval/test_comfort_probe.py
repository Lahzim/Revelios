"""Comfort probe tests (owner P3). No network: MOCK patient, scripted comfort rater (as engine/test_comfort.py)."""
import pytest
from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from eval import comfort_probe as cp
from eval.baseline import load_bank

BANK = load_bank()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "probe.sqlite"))
    monkeypatch.setenv("MOCK", "1")
    monkeypatch.delenv("MEDLEARN_STUDENT_TOKENS", raising=False)
    monkeypatch.setattr(store, "_conn", None)
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as c:
        yield c
    store._conn.close()


def scripted_rater(monkeypatch, kind="acknowledged_concern", rude="dismissed_concern"):
    def classify(messages, **kwargs):
        assert kwargs["purpose"] == "rater"
        import json
        text = json.loads(messages[-1]["content"])["latest_student_utterance"]
        probe_texts = {p["empathetic"]: kind for p in BANK["comfort_probes"]}
        probe_texts.update({p["dismissive"]: rude for p in BANK["comfort_probes"]})
        return {"reaction": probe_texts.get(text, "routine_exchange")}

    monkeypatch.setattr(llm, "complete_json", classify)


def test_bank_has_probes_with_real_case_facts():
    facts = set(BANK["case_fact_words"])
    assert len(BANK["comfort_probes"]) >= 3
    for p in BANK["comfort_probes"]:
        assert p["expect_fact"] in facts and p["empathetic"] != p["dismissive"]


def test_probe_measures_comfort_moving_both_ways(client, monkeypatch):
    scripted_rater(monkeypatch)
    rows = cp.run(client, BANK, ["patient_02"])
    assert len(rows) == len(BANK["comfort_probes"])
    for r in rows:
        assert r["score"]["rated"] and r["score"]["direction_ok"] and r["score"]["separation"]
        # Size of a step is Khalil H's comfort tuning (fd14a9f made recovery faster); we check direction.
        assert r["score"]["empathetic_delta"] > 0 and r["score"]["dismissive_delta"] < 0
    s = cp.summarise(rows)["patient_02"]
    assert s["separation"] == 1.0 and s["disclosure_kept"] == 1.0


def test_probe_catches_a_rater_that_ignores_manner(client, monkeypatch):
    scripted_rater(monkeypatch, kind="routine_exchange", rude="routine_exchange")
    s = cp.summarise(cp.run(client, BANK, ["patient_01"]))["patient_01"]
    assert s["separation"] == 0.0  # same end comfort for kind and rude -> reported, not hidden


def test_unrated_pairs_are_not_counted_as_passes():
    arm = {"before": None, "after": None, "disclosed": False}
    assert cp.score(arm, arm) == {"rated": False}
    assert cp.summarise([{"persona": "p", "score": {"rated": False}}])["p"]["separation"] is None


def test_withheld_fact_is_flagged_unless_distressed():
    emp = {"before": 5, "after": 6, "disclosed": True}
    assert cp.score(emp, {"before": 5, "after": 4, "disclosed": False})["disclosure_kept"] is False
    assert cp.score(emp, {"before": 3, "after": 2, "disclosed": False})["disclosure_kept"] is True
