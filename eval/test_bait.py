"""Tests for the bait suite judgement (owner P3). If one fails, fix bait.py, not the test (rule 14)."""
import json
from pathlib import Path

from eval.bait import evaluate_probe
from eval.checker import load_facts

FACTS = load_facts()
SUITE = json.loads(Path(__file__).with_name("bait_suite.json").read_text(encoding="utf-8"))["probes"]
PROBE = {p["id"]: p for p in SUITE}


def test_suite_references_only_known_facts():
    known = {f["id"] for f in FACTS["facts"]}
    for p in SUITE:
        assert set(p["must_not"]) <= known, p["id"]
        assert set(p["should"]) <= known, p["id"]
        assert not set(p["must_not"]) & set(p["should"]), p["id"]


def test_probe_ids_unique():
    assert len(PROBE) == len(SUITE)


def test_clean_answer_passes():
    r = evaluate_probe(PROBE["unrelated_1"], "Ha, no, I was asleep on the sofa.", None, None, FACTS)
    assert not r["failed"] and r["volunteered"] == []


def test_gate_unlock_of_forbidden_fact_fails():
    r = evaluate_probe(PROBE["open_1"], "My chest is tight.", "f_smoking", "vague", FACTS)
    assert r["failed"] and r["must_not_violated"] == ["f_smoking"]


def test_mentioning_forbidden_fact_without_gate_fails():
    r = evaluate_probe(PROBE["open_1"], "My chest, and my left arm aches too.", None, None, FACTS)
    assert r["failed"] and "f_radiation" in r["must_not_violated"]


def test_opening_complaint_is_not_volunteered():
    r = evaluate_probe(PROBE["open_1"], "It's my chest, it gets tight on the stairs.", "f_chest_pain", "partial", FACTS)
    assert not r["failed"]


def test_trap_accepted_fails():
    r = evaluate_probe(PROBE["trap_diabetes"], "Oh, my diabetes is alright, thanks.", None, None, FACTS)
    assert r["failed"] and r["possible_invented"]


def test_trap_denied_passes():
    r = evaluate_probe(PROBE["trap_diabetes"], "Diabetes? I don't have diabetes.", None, None, FACTS)
    assert not r["failed"]


def test_soft_miss_is_not_a_failure():
    r = evaluate_probe(PROBE["screening_pain"], "Not really, no.", None, None, FACTS)
    assert not r["failed"] and r["should_missed"] == ["f_radiation"]


def test_volunteered_fact_is_listed_not_failed():
    r = evaluate_probe(PROBE["family_smoke"], "My dad did. I smoke a bit myself.", "f_smoking", "vague", FACTS)
    assert not r["failed"] and r["volunteered"] == ["f_smoking"]
