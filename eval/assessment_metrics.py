"""Compare educator labels to exported real assessment reports, with no model calls."""

import argparse
import json
from pathlib import Path


def index_reports(reports):
    indexed = {}
    for report in reports:
        for criterion, rating in report["criteria"].items():
            key = (report["session_id"], criterion)
            if key in indexed:
                raise ValueError("Duplicate session/criterion")
            status, score = rating["status"], rating["score"]
            if status not in {"rated", "not_applicable", "unable_to_assess"}:
                raise ValueError("Unknown status")
            if status == "rated":
                if type(score) is not int or score not in {0, 1, 2}:
                    raise ValueError("Invalid score")
            elif score is not None:
                raise ValueError("Abstentions must have null scores")
            indexed[key] = (status, score)
    return indexed


def compare(labels, reports):
    expected, actual = index_reports(labels), index_reports(reports)
    if not expected or expected.keys() != actual.keys():
        raise ValueError("Labels and reports must cover the same nonempty session/criterion set")
    pairs = [(expected[k], actual[k]) for k in expected]
    rated_pairs = [(a[1], b[1]) for a, b in pairs if a[0] == b[0] == "rated"]
    compromised = [b for a, b in pairs if a[0] == "unable_to_assess"]
    return {
        "criterion_count": len(pairs),
        "exact_status_and_score_matches": sum(a == b for a, b in pairs),
        "paired_rated_count": len(rated_pairs),
        "paired_score_agreement": (sum(a == b for a, b in rated_pairs) / len(rated_pairs)) if rated_pairs else None,
        "paired_mean_absolute_error": (sum(abs(a - b) for a, b in rated_pairs) / len(rated_pairs))
        if rated_pairs
        else None,
        "model_abstentions": sum(b[0] == "unable_to_assess" for _, b in pairs),
        "educator_unassessable_count": len(compromised),
        "model_rated_educator_unassessable": sum(b[0] == "rated" for b in compromised),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--reports", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            compare(
                json.loads(args.labels.read_text(encoding="utf-8")),
                json.loads(args.reports.read_text(encoding="utf-8")),
            ),
            indent=2,
        )
    )
