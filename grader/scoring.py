"""Deterministic, versioned percentage aggregation. Never generates rubric judgments."""

from fractions import Fraction

LEGACY_VERSION = "bedside-weighted-closure-60-v1"
PREVIOUS_VERSION = "bedside-weighted-closure-60-v2"
CURRENT_VERSION = "bedside-weighted-closure-60-v3"
UNAVAILABLE_PRACTICE_PERCENTAGE = 70
WEIGHTS = {
    LEGACY_VERSION: {"communication": 15, "history": 25, "closure": 60},
    PREVIOUS_VERSION: {"communication": 25, "history": 15, "closure": 60},
    CURRENT_VERSION: {"communication": 25, "history": 15, "closure": 60},
}
SECTIONS = (
    ("communication", "Communication", frozenset({
        "opening", "clarification", "patient_perspective", "clear_language", "patient_choice",
    })),
    ("history", "History-taking", frozenset({
        "relevant_history", "clinical_characterization", "clinical_timing", "clinical_radiation",
        "clinical_triggers_relief", "clinical_associated_symptoms", "clinical_relevant_history",
        "clinical_chest_discomfort", "clinical_breathlessness",
    })),
    ("closure", "Synthesis and closure", frozenset({"synthesis"})),
)
# Reasoning is displayed separately. It must not change the requested closure weight.
UNWEIGHTED = frozenset({"clinical_reasoning"})


def grading_policy(criteria: dict, *, version: str = LEGACY_VERSION) -> dict:
    """Build the named policy. Keep the original default for existing callers."""
    weights = WEIGHTS[version]
    assigned = set().union(*(keys for _, _, keys in SECTIONS), UNWEIGHTED)
    return {
        "version": version,
        "sections": [
            {"id": key, "title": title, "weight": weights[key],
             "criterion_ids": [criterion for criterion in criteria if criterion in keys]}
            for key, title, keys in SECTIONS
        ],
        "unweighted_criteria": [key for key in criteria if key in UNWEIGHTED],
        "unmapped_criteria": [key for key in criteria if key not in assigned],
    }


def rounded(value: Fraction) -> int:
    """Round nonnegative percentages half up, once at the presentation boundary."""
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def summarize(snapshot: dict, report: dict | None, *, practice_grade: bool = False) -> dict:
    # Imported here so assessment can attach this result without a module cycle.
    from grader.assessment import Findings, Release, fingerprint, validate

    release_data = snapshot.get("release")
    release_data = release_data if isinstance(release_data, dict) else {}
    cards = release_data.get("criteria")
    cards = cards if isinstance(cards, dict) else {}
    pinned = snapshot.get("grading_policy")
    version = pinned.get("version") if isinstance(pinned, dict) else None
    if not isinstance(version, str) or version not in WEIGHTS:
        version = CURRENT_VERSION
    policy = grading_policy(cards, version=version)
    count_na_as_zero = version == CURRENT_VERSION
    reasons = []
    publishable = False
    as_recorded = release_data.get("transcript_policy") == "as_recorded"
    if report is None:
        reasons.append("Run the assessment to receive grades.")
    elif report.get("mock") or snapshot.get("mock"):
        reasons.append("Demonstration mode has no measured grades.")
    elif pinned != policy:
        reasons.append("This assessment has no matching weighted grading policy. Prepare a new assessment.")
    elif report.get("input_sha256") != fingerprint(snapshot):
        reasons.append("The report does not match the frozen assessment input.")
    elif (
        report.get("status") not in {"assessed", "needs_review"}
        or (report.get("review") or {}).get("verdict") != "supported"
        or report.get("validation_failure")
        or report.get("provider_failure")
        or any(code != "insufficient_or_compromised_evidence" for code in report.get("reason_codes", []))
    ):
        reasons.append("The assessment did not produce supported grades. See the assessment status.")
    else:
        try:
            release = Release.model_validate(release_data)
            findings = Findings.model_validate({
                **{key: report[key] for key in ("criteria", "integrity_flags", "strengths", "actions")},
                "diagnosis_claims": report.get("diagnosis_claims", []),
            })
            validate(findings, release, snapshot["turns"])
            if any(
                rating.status == "rated" and type(report["criteria"][key].get("score")) is not int
                for key, rating in findings.criteria.items()
            ):
                raise ValueError("Scores must be integers")
            # Recheck the excerpt rule at this boundary as well as in the assessor.
            if not as_recorded and snapshot.get("transcript_complete") is not True and any(
                rating.score == 0 for rating in findings.criteria.values()
            ):
                raise ValueError("Unverified absence-based zero")
            publishable = True
        except (ValueError, TypeError, KeyError):
            reasons.append("The report did not pass rubric and transcript evidence checks.")

    ratings = findings.model_dump()["criteria"] if publishable else {}
    percentages = {}
    for key, rating in ratings.items():
        status = rating["status"]
        if status == "rated":
            percentages[key] = rating["score"] * 50
        else:
            percentages[key] = 0 if count_na_as_zero and status == "not_applicable" else None
    complete = as_recorded or snapshot.get("transcript_complete") is True
    sections = []
    exact = {}
    for section in policy["sections"]:
        keys = section["criterion_ids"]
        not_applicable = [key for key in keys if ratings.get(key, {}).get("status") == "not_applicable"]
        applicable = [key for key in keys if key not in not_applicable]
        rated = [key for key in applicable if percentages.get(key) is not None]
        counted = keys if count_na_as_zero else applicable
        scored = [key for key in counted if percentages.get(key) is not None]
        percentage = None
        if not keys:
            status, reason = "not_applicable", "Outside this rubric. Its weight is not redistributed."
        elif publishable and not counted:
            status, reason = "not_applicable", "No applicable criteria. Its weight is not redistributed."
        elif not publishable:
            status, reason = "unavailable", reasons[0]
        elif not complete:
            status, reason = "partial", "Interview completeness is unverified; section grade withheld."
        elif len(scored) != len(counted):
            status, reason = "partial", "Some criteria lack reliable evidence; section grade withheld."
        else:
            exact[section["id"]] = Fraction(sum(percentages[key] for key in scored), len(scored))
            percentage = rounded(exact[section["id"]])
            status = "available"
            if count_na_as_zero and not_applicable:
                reason = "All criteria in this section count equally. Criteria marked not applicable contribute zero."
            elif as_recorded:
                reason = "Based on what the saved transcript demonstrates, including interrupted fragments."
            else:
                reason = "Based on equally weighted applicable criteria in this section."
        sections.append({
            **section, "status": status, "percentage": percentage, "reason": reason,
            "rated_count": len(rated), "applicable_count": len(applicable), "not_applicable_count": len(not_applicable),
            "contribution": rounded(exact[section["id"]] * section["weight"]) / 100
            if section["id"] in exact else None,
        })

    if publishable:
        if not complete:
            reasons.append("A complete interview is required for the final grade.")
        if policy["unmapped_criteria"]:
            reasons.append("Some rubric criteria have no section mapping; final grade withheld.")
        for section in sections:
            if section["percentage"] is None:
                reasons.append(f'{section["title"]} ({section["weight"]}%) has no supported section grade.')
        if report.get("integrity_flags"):
            reasons.append("Unresolved interview integrity findings prevent a final grade.")
        if any(rating["status"] == "unable_to_assess" for rating in ratings.values()):
            reasons.append("Some required rubric criteria lack reliable evidence.")
    overall = None
    if publishable and not reasons and len(exact) == len(SECTIONS):
        overall = rounded(sum((exact[s["id"]] * Fraction(s["weight"], 100) for s in sections), Fraction()))
    # The 70 % practice default is for criteria the grader could not judge, not for an interview where
    # the student said nothing (ended at once, or a failed start): that gets no grade at all.
    student_spoke = any(turn.get("role") == "student" and str(turn.get("text") or "").strip()
                        for turn in snapshot.get("turns") or [] if isinstance(turn, dict))
    if practice_grade and overall is None and report is not None and not student_spoke:
        reasons.append("The student did not ask anything, so there is nothing to grade.")
    provisional = (practice_grade and overall is None and report is not None and student_spoke
                   and not (snapshot.get("mock") or report.get("mock")))
    criterion_defaults = {}
    used_default = False
    if provisional:
        for section in sections:
            section_id = section["id"]
            if section_id in exact:
                continue
            counted = [key for key in section["criterion_ids"]
                       if count_na_as_zero or ratings.get(key, {}).get("status") != "not_applicable"]
            missing = {key: UNAVAILABLE_PRACTICE_PERCENTAGE for key in counted if percentages.get(key) is None}
            criterion_defaults.update(missing)
            if counted:
                points = sum(missing[key] if key in missing else percentages[key] for key in counted)
                exact[section_id] = Fraction(points, len(counted))
                used_default |= bool(missing)
                section_reason = (f"Unavailable criteria use the {UNAVAILABLE_PRACTICE_PERCENTAGE}% default."
                                  if missing else "This provisional section uses the available criterion scores.")
            elif cards:
                exact[section_id] = Fraction()
                section_reason = "This section is not applicable and contributes zero to the practice grade."
            else:
                exact[section_id] = Fraction(UNAVAILABLE_PRACTICE_PERCENTAGE)
                used_default = True
                section_reason = f"No rubric scores were available. This section uses the {UNAVAILABLE_PRACTICE_PERCENTAGE}% default."
            section.update(
                status="provisional",
                percentage=rounded(exact[section_id]),
                contribution=rounded(exact[section_id] * section["weight"]) / 100,
                reason=section_reason,
            )
        overall = rounded(sum((exact[s["id"]] * Fraction(s["weight"], 100) for s in sections), Fraction()))
    if provisional:
        grade_reason = (f"Unavailable grades use a {UNAVAILABLE_PRACTICE_PERCENTAGE}% default."
                        if used_default else "This provisional grade uses the available section scores.")
    else:
        grade_reason = "Weighted from section scores before rounding." if overall is not None else " ".join(reasons)
    weights = WEIGHTS[policy["version"]]
    return {
        "policy_version": policy["version"], "policy_sha256": fingerprint(policy),
        "status": "provisional" if provisional else "available" if overall is not None else "unavailable",
        "percentage": overall, "sections": sections, "criterion_percentages": percentages,
        "criterion_defaults": criterion_defaults,
        "criterion_statuses": {key: rating["status"] for key, rating in ratings.items()},
        "not_applicable_counts_as_zero": count_na_as_zero,
        "unweighted_criteria": policy["unweighted_criteria"], "unmapped_criteria": policy["unmapped_criteria"],
        "reason": grade_reason,
        "formula": f'Closure × {weights["closure"]}% + communication × {weights["communication"]}% '
                   f'+ history-taking × {weights["history"]}%',
        "formative": True,
        "basis": "as_recorded" if as_recorded else "verified",
    }
