from grader.assessment import CriterionReview, Rating, Release, resolve_criterion_review
from grader.evidence import explicit_acknowledgment
from grader.output_schema import output_schema
from grader.test_scoring import assessment_fixture


def test_saved_opening_omission_and_agreed_inapplicability_are_reviewable():
    snapshot, report = assessment_fixture()
    release = Release.model_validate({
        **snapshot["release"], "prompt_version": "automatic-flow-16", "transcript_policy": "as_recorded",
    })
    release.criteria["clarification"].allow_na = True
    turns = [
        {"id": 1, "role": "student", "text": "Hello."},
        {"id": 2, "role": "patient", "text": "I'm worried about my cough."},
        {"id": 3, "role": "student", "text": "When did it start?"},
    ]
    decisions = {key: {"decision": "accept", "rationale": "Checked."} for key in release.criteria}
    decisions["opening"] = {"decision": "omitted", "rationale": "No invitation in the saved interview."}
    decisions["clarification"] = {"decision": "not_applicable", "rationale": "No unclear cue."}
    decisions["patient_perspective"] = {"decision": "omitted", "rationale": "No response to the concern."}
    proposed = {key: Rating.model_validate(value) for key, value in report["criteria"].items()}
    proposed["clarification"] = Rating(status="not_applicable", score=None, question_turn_id=None,
                                      evidence=[], rationale="No unclear cue.")

    review, audit = resolve_criterion_review({
        "criterion_reviews": decisions,
        "content_review": {"feedback": "withhold", "diagnosis_claims": "withhold", "rationale": "Checked."},
    }, release, turns=turns, proposed=proposed)

    assert review.corrections["opening"].score == 0
    assert review.corrections["opening"].evidence[0].turn_id == 1
    assert audit.criterion_reviews["clarification"].decision == "accept"
    assert "clarification" not in review.corrections
    assert review.corrections["patient_perspective"].status == "unable_to_assess"


def test_reviewer_can_mark_opening_omitted_and_withhold_an_uninterpretable_optional_cue():
    snapshot, _ = assessment_fixture()
    release = Release.model_validate({
        **snapshot["release"], "prompt_version": "automatic-flow-16", "transcript_policy": "as_recorded",
        "rubric_version": "automatic-flow-test", "assessment_scope": "conversation",
    })
    release.criteria["clarification"].allow_na = True
    turns = [{"id": 1, "role": "student", "text": "Hello.", "idx": 1}]
    schema = output_schema(CriterionReview.model_json_schema(), "review", release, turns, complete=True)
    decisions = schema["properties"]["criterion_reviews"]["properties"]
    assert {"$ref": "#/$defs/OmittedCriterionDecision"} in decisions["opening"]["anyOf"]
    assert {"$ref": "#/$defs/CriterionDecision"} in decisions["clarification"]["anyOf"]


def test_literal_acknowledgment_preserves_the_student_and_patient_citations():
    patient = {"id": 1, "role": "patient", "text": "I’m a bit nervous about this."}
    student = {"id": 2, "role": "student", "text": "I'm sorry to hear that. When did it start?"}
    assert explicit_acknowledgment([patient, student]) == [
        {"turn_id": 2, "quote": "I'm sorry to hear that"},
        {"turn_id": 1, "quote": "I’m a bit nervous"},
    ]
    assert not explicit_acknowledgment([patient, {**student, "text": "When did it start?"}])
    assert not explicit_acknowledgment([{**patient, "text": "If I am nervous, I usually go for a walk."}, student])
