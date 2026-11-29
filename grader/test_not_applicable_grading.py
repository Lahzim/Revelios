"""Check optional-criterion arithmetic while preserving historical grades."""

from grader.scoring import CURRENT_VERSION, PREVIOUS_VERSION, grading_policy
from grader.test_scoring import assessment_fixture, result


def test_not_applicable_counts_as_zero_only_under_the_new_policy():
    snapshot, report = assessment_fixture()
    cards = snapshot["release"]["criteria"]
    cards["clarification"]["allow_na"] = True
    report["criteria"]["clarification"].update(status="not_applicable", score=None, question_turn_id=None, evidence=[])

    snapshot["grading_policy"] = grading_policy(cards, version=PREVIOUS_VERSION)
    previous = result(snapshot, report)
    assert previous["percentage"] == 100
    assert previous["criterion_percentages"]["clarification"] is None

    snapshot["grading_policy"] = grading_policy(cards, version=CURRENT_VERSION)
    grading = result(snapshot, report)
    assert grading["criterion_statuses"]["clarification"] == "not_applicable"
    assert grading["criterion_percentages"]["clarification"] == 0
    assert grading["sections"][0]["percentage"] == 75
    assert grading["sections"][0]["not_applicable_count"] == 1
    assert grading["percentage"] == 94


def test_an_unassessable_criterion_does_not_become_a_zero():
    snapshot, report = assessment_fixture()
    snapshot["grading_policy"] = grading_policy(snapshot["release"]["criteria"], version=CURRENT_VERSION)
    report["criteria"]["synthesis"].update(status="unable_to_assess", score=None, question_turn_id=None, evidence=[])
    report.update(status="needs_review", reason_codes=["insufficient_or_compromised_evidence"])

    grading = result(snapshot, report)
    assert grading["criterion_percentages"]["synthesis"] is None
    assert grading["sections"][2]["status"] == "partial"
    assert grading["percentage"] is None
