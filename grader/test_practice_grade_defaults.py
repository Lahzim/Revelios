import pytest

from grader.assessment import fingerprint
from grader.scoring import CURRENT_VERSION, grading_policy, summarize
from grader.test_scoring import assessment_fixture


def test_unavailable_closure_uses_70_percent_with_the_existing_weight():
    snapshot, report = assessment_fixture()
    report.update(status="needs_review", reason_codes=["insufficient_or_compromised_evidence"],
                  input_sha256=fingerprint(snapshot))
    report["criteria"]["synthesis"].update(status="unable_to_assess", score=None, question_turn_id=None, evidence=[])

    assert summarize(snapshot, report)["percentage"] is None
    grade = summarize(snapshot, report, practice_grade=True)
    assert (grade["percentage"], grade["status"]) == (82, "provisional")
    assert [section["percentage"] for section in grade["sections"]] == [100, 100, 70]
    assert grade["criterion_percentages"]["synthesis"] is None
    assert grade["criterion_defaults"] == {"synthesis": 70}


def test_partial_section_preserves_earned_scores_and_the_not_applicable_zero():
    snapshot, report = assessment_fixture(2, 0, 0)
    cards = snapshot["release"]["criteria"]
    cards["clarification"]["allow_na"] = True
    snapshot["grading_policy"] = grading_policy(cards, version=CURRENT_VERSION)
    report.update(status="needs_review", reason_codes=["insufficient_or_compromised_evidence"],
                  input_sha256=fingerprint(snapshot))
    for key, status in (("opening", "unable_to_assess"), ("clarification", "not_applicable")):
        report["criteria"][key].update(status=status, score=None, question_turn_id=None, evidence=[])

    grade = summarize(snapshot, report, practice_grade=True)
    assert [section["percentage"] for section in grade["sections"]] == [68, 0, 0]
    assert grade["percentage"] == 17
    assert grade["criterion_percentages"]["clarification"] == 0
    assert grade["criterion_defaults"] == {"opening": 70}


@pytest.mark.parametrize("with_rubric", [True, False])
def test_unavailable_assessment_defaults_to_70_only_in_the_practice_view(with_rubric):
    snapshot, _ = assessment_fixture()
    if not with_rubric:
        snapshot.pop("release")
    report = {"status": "unable_to_assess", "reason_codes": ["assessment_interrupted"]}

    grade = summarize(snapshot, report, practice_grade=True)
    assert (grade["percentage"], grade["status"]) == (70, "provisional")
    assert [section["percentage"] for section in grade["sections"]] == [70, 70, 70]
    assert grade["criterion_percentages"] == {}
    assert summarize(snapshot, report)["percentage"] is None
    assert summarize(snapshot, {**report, "mock": True}, practice_grade=True)["percentage"] is None


@pytest.mark.parametrize("turns", [[], [{"role": "patient", "text": "Hello."}], [{"role": "student", "text": "  "}]])
def test_no_default_grade_when_the_student_said_nothing(turns):
    """A failed start or an interview ended at once must not show a 70 % ring."""
    snapshot, _ = assessment_fixture()
    snapshot["turns"] = turns
    report = {"status": "unable_to_assess", "reason_codes": ["incomplete_transcript"]}
    grade = summarize(snapshot, report, practice_grade=True)
    assert grade["percentage"] is None and grade["status"] == "unavailable"
    assert "did not ask anything" in grade["reason"]
