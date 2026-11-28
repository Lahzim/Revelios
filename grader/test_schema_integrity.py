"""Offline regressions for integrity-constrained generation and required closure."""

import unittest

from grader.assessment import Findings, Review
from grader.conversation import build_context
from grader.output_schema import output_schema
from grader.test_pipeline import station


class SchemaIntegrity(unittest.TestCase):
    def test_flagged_criterion_has_only_a_withheld_generation_branch(self):
        snapshot = station()
        release = build_context(snapshot)
        schema = output_schema(Findings.model_json_schema(), "grading", release, snapshot["turns"], True,
                               [{"affected": ["opening"]}])
        self.assertEqual(schema["properties"]["criteria"]["properties"]["opening"],
                         {"$ref": "#/$defs/WithheldRating"})
        withheld = schema["$defs"]["WithheldRating"]["properties"]
        self.assertEqual(withheld["status"]["enum"], ["unable_to_assess"])
        self.assertEqual(withheld["score"], {"type": "null"})
        self.assertEqual(withheld["student_evidence"]["maxItems"], 0)

    def test_reviewer_cannot_generate_a_scored_override_of_a_compromised_criterion(self):
        snapshot = station()
        schema = output_schema(Review.model_json_schema(), "review", build_context(snapshot), snapshot["turns"], True,
                               [{"affected": ["clear_language"]}])
        choices = schema["properties"]["corrections"]["properties"]["clear_language"]["anyOf"]
        self.assertEqual(choices, [{"$ref": "#/$defs/WithheldRating"}, {"type": "null"}])

    def test_closure_is_required_in_every_automatic_interview_profile(self):
        snapshot = station()
        for profile in ("general", "chest_discomfort", "suspected_heart_attack"):
            with self.subTest(profile=profile):
                release = build_context({**snapshot, "assessment_profile": profile})
                self.assertFalse(release.criteria["synthesis"].allow_na)
                schema = output_schema(Findings.model_json_schema(), "grading", release, snapshot["turns"], True)
                self.assertEqual(schema["properties"]["criteria"]["properties"]["synthesis"],
                                 {"$ref": "#/$defs/RequiredRating"})
