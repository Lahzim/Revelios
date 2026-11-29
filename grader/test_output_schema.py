"""Constrained generation and provider-boundary regressions; no live inference."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import llm
from grader.assessment import ConversationIntegrity, Findings, Release, Review, assess, validate
from grader.output_schema import decode_output, output_schema
from grader.test_pipeline import outputs, station


class ConstrainedAssessment(unittest.TestCase):
    def setUp(self):
        self.snapshot = station()
        self.snapshot["release"]["assessment_scope"] = "conversation"
        self.release = Release.model_validate(self.snapshot["release"])

    def schema(self, stage="grading", complete=True):
        model = {"integrity": ConversationIntegrity, "grading": Findings, "review": Review}[stage]
        return output_schema(model.model_json_schema(), stage, self.release, self.snapshot["turns"], complete)

    def test_student_and_patient_evidence_have_distinct_allowed_ids(self):
        schema = self.schema()
        self.assertEqual(schema["$defs"]["StudentCitation"]["properties"]["turn_id"]["enum"], [4])
        self.assertEqual(schema["$defs"]["PatientCitation"]["properties"]["turn_id"]["enum"], [2])
        rated = schema["$defs"]["RequiredRating"]["anyOf"][0]["properties"]
        self.assertEqual(rated["student_evidence"]["minItems"], 1)
        self.assertNotIn("question_turn_id", rated)
        self.assertEqual(schema["$defs"]["Feedback"]["properties"]["evidence"]["items"],
                         {"$ref": "#/$defs/StudentCitation"})

    def test_unknown_completeness_prevents_generated_zero_and_required_na(self):
        schema = self.schema(complete=False)
        variants = schema["$defs"]["RequiredRating"]["anyOf"]
        self.assertEqual(variants[0]["properties"]["score"]["enum"], [1, 2])
        self.assertEqual([v["properties"]["status"]["enum"] for v in variants], [["rated"], ["unable_to_assess"]])
        self.assertEqual(schema["properties"]["criteria"]["properties"]["opening"],
                         {"$ref": "#/$defs/RequiredRating"})

    def test_all_output_objects_are_closed_and_have_required_properties(self):
        def inspect(value):
            if isinstance(value, dict):
                if value.get("type") == "object":
                    self.assertIs(value["additionalProperties"], False)
                    self.assertEqual(set(value["required"]), set(value["properties"]))
                for item in value.values():
                    inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)
        for stage in ("integrity", "grading", "review"):
            with self.subTest(stage=stage):
                inspect(self.schema(stage))

    def test_decoding_preserves_exact_learner_and_context_quotes(self):
        raw = outputs()[1]
        rating = raw["criteria"]["opening"]
        student = {"turn_id": 4, "quote": "Where shall we start?"}
        patient = {"turn_id": 2, "quote": "I am unsure."}
        rating.update(question_turn_id=None, student_evidence=[student], evidence=[student, patient])
        decoded = decode_output("grading", raw)
        self.assertIn("student_evidence", raw["criteria"]["opening"])
        self.assertEqual(decoded["criteria"]["opening"]["evidence"], [student, patient])
        self.assertNotIn("student_evidence", decoded["criteria"]["opening"])
        validate(Findings.model_validate(decoded), self.release, self.snapshot["turns"])

    def test_patient_only_credit_is_still_rejected_after_decoding(self):
        raw = outputs()[1]
        raw["criteria"]["opening"].update(question_turn_id=None, student_evidence=[],
                                           evidence=[{"turn_id": 2, "quote": "I am unsure."}])
        with self.assertRaisesRegex(ValueError, "missing student evidence"):
            validate(Findings.model_validate(decode_output("grading", raw)), self.release, self.snapshot["turns"])

    def test_null_review_corrections_do_not_create_a_new_rating(self):
        schema = self.schema("review")
        self.assertEqual(schema["properties"]["corrections"]["required"], ["opening"])
        decoded = decode_output("review", {"verdict": "supported", "reason_codes": [], "corrections": {"opening": None}})
        self.assertEqual(Review.model_validate(decoded).corrections, {})

    def test_assessment_passes_auditable_schema_to_supported_provider(self):
        self.snapshot["model"] = "gpt-4o-mini"
        with patch("grader.assessment.llm.text_model", return_value=("openai", "gpt-4o-mini")), \
             patch("grader.assessment.llm.complete_json", side_effect=outputs()) as model, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(self.snapshot)
        self.assertEqual(report["status"], "assessed")
        for call in model.call_args_list:
            # Since 2f291dc complex schemas go in JSON mode (the strict decoder rejected them); the prompt
            # always carries the exact schema, and when strict output is used it is that same schema.
            prompt_schema = json.loads(call.args[0][1]["content"])["output_schema"]
            if "response_schema" in call.kwargs:
                self.assertEqual(call.kwargs["response_schema"], prompt_schema)

    def test_llm_gateway_sends_strict_schema_without_retry_or_direct_sdk_calls(self):
        client = MagicMock()
        client.with_options.return_value = client
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='{"ok":true}'))],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1), model="gpt-4o-mini",
        )
        schema = {"type": "object", "properties": {"ok": {"type": "boolean"}},
                  "required": ["ok"], "additionalProperties": False}
        with patch.dict("os.environ", MOCK="0"), patch("llm._get_client", return_value=(client, "openai")), \
             patch("llm.store.log_llm_call"):
            result = llm.complete_json([{"role": "system", "content": "Return JSON"}],
                                       purpose="grader", response_schema=schema)
        self.assertEqual(result, {"ok": True})
        client.with_options.assert_called_once_with(timeout=60.0, max_retries=0)
        sent = client.chat.completions.create.call_args.kwargs["response_format"]
        self.assertEqual(sent, {"type": "json_schema", "json_schema": {
            "name": "bedside_assessment", "strict": True, "schema": schema,
        }})
        self.assertEqual(client.chat.completions.create.call_count, 1)
