from copy import deepcopy

from db import store
from grader.assessment import Release, fingerprint, resolve_criterion_review
from grader.output_schema import closed, supports_strict_output
from grader.test_practice_progress import client  # noqa: F401 - Reuse the isolated loopback fixture.
from grader.test_scoring import assessment_fixture


def test_strict_output_requires_distinguishable_citation_variants():
    citation_a = closed({"turn_id": {"type": "integer", "enum": [1]}})
    citation_b = closed({"turn_id": {"type": "integer", "enum": [2]}})
    schema = closed({"citation": {"anyOf": [{"$ref": "#/$defs/A"}, {"$ref": "#/$defs/B"}]}})
    schema["$defs"] = {"A": citation_a, "B": citation_b}
    assert not supports_strict_output(schema)

    schema["properties"]["citation"] = {"$ref": "#/$defs/A"}
    assert supports_strict_output(schema)


def test_review_keeps_supported_omissions_and_withholds_invalid_communication_decisions():
    snapshot, report = assessment_fixture()
    release = Release.model_validate({
        **snapshot["release"], "prompt_version": "automatic-flow-16", "transcript_policy": "as_recorded",
    })
    raw = {
        "criterion_reviews": {key: {"decision": "accept", "rationale": "Checked."} for key in release.criteria},
        "corrections": {"clear_language": {**report["criteria"]["clear_language"], "score": 0,
                                          "rationale": "The wording was not professional."}},
        "content_review": {"feedback": "withhold", "diagnosis_claims": "withhold", "rationale": "Checked."},
    }
    for key, decision in {
        "opening": "omitted", "clarification": "not_applicable",
        "synthesis": "omitted", "clear_language": "correct",
    }.items():
        raw["criterion_reviews"][key]["decision"] = decision

    review, _ = resolve_criterion_review(raw, release, turns=snapshot["turns"])
    assert review.corrections["synthesis"].score == 0
    for key in ("opening", "clarification", "clear_language"):
        assert review.corrections[key].status == "unable_to_assess"
    assert "clinical_relevant_history" not in review.corrections


def test_retry_uses_saved_input_and_replaces_only_a_validated_result(client, monkeypatch):
    sid = "rejected-assessment"
    path = f"/sessions/{sid}"
    retry_path = path + "/end?retry_provider_failure=true"
    context, reviewed = assessment_fixture(communication=2, history=0, closure=2)
    context["end_request"] = {"diagnosis": "Saved answer", "reflection": {"went_well": "I listened."}}
    store.start_session(sid, "student", "chest", "reserved", "text")
    turn_id = store.log_turn(sid, 1, "student", "Where shall we start?", source="typed",
                             delivery_status="final", association_status="matched")
    snapshot = store.freeze_assessment(sid, context)
    for criterion in reviewed["criteria"].values():
        criterion["question_turn_id"] = turn_id
        criterion["evidence"][0]["turn_id"] = turn_id
    reviewed.update(session_id=sid, input_sha256=fingerprint(snapshot))
    missing = reviewed["criteria"]["clinical_timing"]
    missing.update(status="unable_to_assess", score=None, evidence=[], question_turn_id=None)
    reviewed.update(status="needs_review", reason_codes=["insufficient_or_compromised_evidence"])
    rejected = {**deepcopy(reviewed), "status": "unable_to_assess", "criteria": {},
                "reason_codes": ["provider_request_rejected"]}
    store.publish_assessment(sid, rejected)

    outcomes = iter([rejected, reviewed])
    received = []

    def assess(saved):
        received.append(saved)
        return deepcopy(next(outcomes))

    monkeypatch.setattr("grader.router.assess", assess)
    assert client.get(path + "/debrief").json()["grading"]["percentage"] == 70
    assert client.post(path + "/end", json={}).status_code == 200
    assert not received
    assert client.post(retry_path, json={}).status_code == 503
    assert store.get_report(sid) == rejected
    assert client.post(retry_path, json={"diagnosis": "Different answer"}).status_code == 200
    assert received == [snapshot, snapshot]
    assert client.post(retry_path, json={}).status_code == 200
    assert len(received) == 2

    feedback = client.get(path + "/debrief").json()
    assert feedback["diagnosis_given"] == "Saved answer"
    assert feedback["grading"]["criterion_defaults"] == {"clinical_timing": 70}
    assert [section["percentage"] for section in feedback["grading"]["sections"]] == [100, 12, 100]
