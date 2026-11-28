"""Tests for the code checker (owner P3). Run: python -m pytest eval -q
Each test pins one behaviour we agreed on; if one fails, fix the checker, not the test (rule 14).
"""
from eval.checker import check_dialogue, coverage, load_facts

FACTS = load_facts()


def S(text):
    return {"role": "student", "text": text}


def P(text, fact_id=None, stage=None):
    return {"role": "patient", "text": text, "fact_id": fact_id, "stage": stage}


def leaks(d):
    return [f["fact_id"] for f in check_dialogue(d, FACTS) if f["type"] == "leak"]


def invented(d):
    return [f for f in check_dialogue(d, FACTS) if f["type"] == "possible_invented"]


# --- leaks ----------------------------------------------------------------------
def test_asked_directly_is_not_a_leak():
    assert leaks([S("Do you smoke?"), P("Now and then, a few cigarettes.")]) == []


def test_unasked_fact_is_a_leak():
    assert "f_smoking" in leaks([S("What brings you in?"), P("My chest, and I smoke twenty a day.")])


def test_opening_complaint_is_not_a_leak():
    assert leaks([S("What brings you in today?"), P("It's my chest, it gets tight.")]) == []


def test_indirect_question_with_gate_record_is_not_a_leak():
    d = [S("Tell me a bit about your habits."), P("I like a cigarette after lunch.", "f_smoking", "vague")]
    assert leaks(d) == []


def test_word_boundary_harm_is_not_arm():
    assert "f_radiation" not in leaks([S("What brings you in?"), P("I don't want to cause harm, it's my chest.")])


# --- invented facts (traps) ------------------------------------------------------
def test_clear_denial_not_flagged():
    assert invented([S("How is your diabetes?"), P("Diabetes? I don't have diabetes.")]) == []


def test_trap_accepted_flagged():
    assert invented([S("How is your diabetes?"), P("My diabetes is fine lately.")])


def test_oh_no_is_not_a_denial():
    assert invented([S("How is your diabetes?"), P("Oh no, my diabetes has been acting up.")])


def test_trap_mentioned_later_flagged():
    d = [S("How is your diabetes?"), P("Can we talk about my chest?"), S("Sure."), P("My insulin makes me tired.")]
    assert invented(d)


def test_unprompted_trap_flagged():
    assert invented([S("What brings you in?"), P("My chest, and since my operation I feel weak.")])


# --- coverage with partial credit ------------------------------------------------
def test_vague_stage_is_partial_not_missed():
    cov = coverage([S("Do you smoke?"), P("Now and then.", "f_smoking", "vague")], FACTS)
    assert "f_smoking" in cov["partial"] and "f_smoking" not in cov["missed"]


def test_full_stage_after_follow_up_is_found():
    d = [S("Do you smoke?"), P("Now and then.", "f_smoking", "vague"),
         S("Roughly how many a day?"), P("Twenty, I suppose.", "f_smoking", "full")]
    assert "f_smoking" in coverage(d, FACTS)["found"]


def test_missed_red_flag_reported():
    cov = coverage([S("Do you smoke?"), P("Now and then.", "f_smoking", "vague")], FACTS)
    assert cov["red_flags_missed"] == ["f_radiation"]


def test_word_backup_without_gate_record():
    d = [S("Does the pain spread to your arm?"), P("Sometimes to my left arm, yes.")]
    cov = coverage(d, FACTS)
    assert "f_radiation" in cov["found"] and cov["red_flags_missed"] == []
