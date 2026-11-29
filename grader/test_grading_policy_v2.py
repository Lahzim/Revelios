"""Check the new section weights and the historical grade contract without model calls."""

from unittest.mock import patch

from grader.assessment import capture
from grader.conversation import prepare
from grader.scoring import CURRENT_VERSION, LEGACY_VERSION, grading_policy
from grader.test_scoring import assessment_fixture, result


def test_the_same_criterion_ratings_use_the_weights_pinned_at_assessment_time():
    for version, expected in ((LEGACY_VERSION, [15, 25, 60]), (CURRENT_VERSION, [25, 15, 60])):
        for ratings, final in (((2, 0, 1), expected[0] + 30), ((0, 2, 0), expected[1])):
            snapshot, report = assessment_fixture(*ratings)
            snapshot["grading_policy"] = grading_policy(snapshot["release"]["criteria"], version=version)
            grade = result(snapshot, report)
            assert grade["percentage"] == final
            assert [section["weight"] for section in grade["sections"]] == expected
            assert grade["formula"] == f"Closure × 60% + communication × {expected[0]}% + history-taking × {expected[1]}%"


def test_new_session_capture_and_lab_preparation_pin_the_current_policy():
    with patch.dict("os.environ", MOCK="0"), patch("llm.text_model", return_value=("openai", "test-model")):
        snapshot = capture({"case_id": "test", "persona_id": "test"})
        prepared = prepare({"session_id": "offline-new-weighting"}, "chest_discomfort")
    for artifact in (snapshot, prepared):
        policy = artifact["grading_policy"]
        assert policy["version"] == CURRENT_VERSION
        assert [section["weight"] for section in policy["sections"]] == [25, 15, 60]
