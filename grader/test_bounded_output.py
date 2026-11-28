"""Finite response-format checks and saved-run invalidation; no live model calls."""

import copy
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from grader.assessment import ASSESSMENT_POLICY, ConversationIntegrity, Findings, Release, Review, assess, fingerprint
from grader.conversation import PROFILES, prepare
from grader.output_schema import output_schema
from grader.test_pipeline import outputs, station


class BoundedOutput(unittest.TestCase):
    def test_every_generated_list_and_free_text_field_has_a_finite_bound(self):
        def inspect(node):
            if isinstance(node, dict):
                if node.get("type") == "array":
                    self.assertIn("maxItems", node)
                    self.assertGreaterEqual(node["maxItems"], node.get("minItems", 0))
                if node.get("type") == "string" and "enum" not in node:
                    self.assertLessEqual(node["maxLength"], 240)
                    self.assertGreaterEqual(node["maxLength"], node.get("minLength", 0))
                for item in node.values():
                    inspect(item)
            elif isinstance(node, list):
                for item in node:
                    inspect(item)
        raw = station()
        raw.pop("release")
        for profile in PROFILES:
            for complete in (True, False):
                snapshot = prepare(raw, profile)
                release = Release.model_validate(snapshot["release"])
                for stage, artifact in (("integrity", ConversationIntegrity), ("grading", Findings), ("review", Review)):
                    with self.subTest(profile=profile, stage=stage, complete=complete):
                        inspect(output_schema(artifact.model_json_schema(), stage, release, raw["turns"], complete))

    def test_generation_uses_short_role_separated_evidence_without_weakening_validation(self):
        raw = station()
        raw["release"]["assessment_scope"] = "conversation"
        raw["turns"].append({"id": 9, "idx": 2, "role": "patient", "text": "Unverified audio",
                             "transcription_quality": "interrupted_or_unverified"})
        schema = output_schema(Findings.model_json_schema(), "grading", Release.model_validate(raw["release"]), raw["turns"], True)
        rating = schema["$defs"]["RequiredRating"]["anyOf"][0]["properties"]
        self.assertEqual(rating["student_evidence"]["maxItems"], 2)
        self.assertEqual(rating["evidence"]["maxItems"], 2)
        self.assertEqual(rating["evidence"]["items"], {"$ref": "#/$defs/PatientCitation"})
        self.assertNotIn(9, schema["$defs"]["PatientCitation"]["properties"]["turn_id"]["enum"])
        self.assertEqual(rating["rationale"]["maxLength"], 240)
        self.assertEqual(schema["$defs"]["Citation"]["properties"]["quote"]["maxLength"], 120)
        self.assertEqual(schema["$defs"]["Feedback"]["properties"]["evidence"]["maxItems"], 1)

    def test_truncation_preview_is_bounded_audit_text_and_never_parsed_as_findings(self):
        partial = '{"criteria": [' + '{"turn_id":4},' * 10000
        error = llm.IncompleteResponseError("length", 12000, 12000, partial)
        details = error.audit_details()
        self.assertEqual(details["output_characters"], len(partial))
        self.assertEqual(details["partial_response_preview"]["prefix"], partial[:1000])
        self.assertEqual(details["partial_response_preview"]["suffix"], partial[-500:])
        self.assertNotIn("partial_response_preview", error.diagnostics())
        self.assertNotIn(partial, str(error))
        with patch.object(llm, "text_model", return_value=("openai", "test-model")), \
             patch.object(llm, "complete_json", side_effect=[outputs()[0], error]) as provider, \
             patch.object(store, "log_assessment_stage") as audit:
            report = assess(station())
        self.assertEqual(provider.call_count, 2)
        self.assertEqual(report["reason_codes"], ["provider_output_limit"])
        self.assertIsNone(report["criteria"]["opening"]["score"])
        self.assertEqual(audit.call_args.args[2]["partial_response_preview"], details["partial_response_preview"])
        self.assertNotIn("partial_response_preview", report["provider_failure"])
        self.assertEqual(llm.IncompleteResponseError("content_filter", 4000, 10, partial).audit_details(), {})

    def test_old_format_is_marked_for_preview_without_rewriting_or_running_it(self):
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        with patch.object(store, "_conn", connection), patch.dict("os.environ", MOCK="0"), \
             patch.object(llm, "text_model", return_value=("openai", "test-model")), TestClient(app) as client:
            raw = station()
            raw.pop("release")
            snapshot = prepare(raw, "general")
            snapshot["policy_sha256"] = "0" * 64
            original = copy.deepcopy(snapshot)
            store.create_lab_run("outdated", snapshot)
            with patch.object(llm, "complete_json") as provider:
                view = client.get("/assessment-lab/runs/outdated").json()
                self.assertTrue(view["requires_preview"])
                self.assertIsNone(view["recovery"])
                result = client.post("/assessment-lab/runs/outdated", json={
                    "confirm": True, "runs": 1, "preview_sha256": view["preview_sha256"],
                }).json()
            provider.assert_not_called()
            self.assertEqual(result["report"]["reason_codes"], ["assessment_protocol_changed"])
            self.assertEqual(store.get_lab_run("outdated")["snapshot"], original)
            with patch.object(llm, "complete_json") as provider:
                fresh = client.post("/assessment-lab/preview", json={"snapshot": original, "profile": "general"}).json()
            provider.assert_not_called()
            self.assertFalse(fresh["requires_preview"])
            self.assertEqual(fresh["prepared"]["turns"], original["turns"])
            self.assertNotEqual(fresh["prepared"]["policy_sha256"], original["policy_sha256"])
            self.assertEqual(fresh["prepared"]["policy_sha256"], fingerprint(ASSESSMENT_POLICY))
