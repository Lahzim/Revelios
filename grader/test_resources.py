"""Resources reach the production scoring entry point with frozen, reviewed provenance."""
import copy
import json
import unittest
from unittest.mock import patch

from grader.assessment import Card, Release, assess
from grader.knowledge import compile_release, research_pack
from grader.test_pipeline import outputs, station


def mapped_station(source_id="calgary_cambridge"):
    data = station()["release"]
    original = data["sources"].pop("test")
    data["sources"][source_id] = original
    data["criteria"]["opening"]["source_ids"] = [source_id]
    return data


def approval_for(source_id):
    return {source_id: {
        "resource_sha256": research_pack()["resource_sha256"][source_id],
        "approver": "Offline test educator", "approved_on": "2026-11-28",
        "rights_record": "Offline test use of authored summaries", "rationale": "Test protocol plumbing",
    }}


class ResourceIntegration(unittest.TestCase):
    def test_catalog_contains_eight_resources_and_valid_draft_cards(self):
        pack = research_pack()
        self.assertEqual(len(pack["sources"]), 8)
        for card in pack["criteria"].values():
            Card.model_validate(card)
            self.assertLessEqual(set(card["source_ids"]), pack["sources"].keys())

    def test_compilation_preserves_station_and_excludes_unrelated_sources(self):
        data = mapped_station()
        before = copy.deepcopy(data)
        compiled = compile_release(data, approval_for("calgary_cambridge"))
        self.assertEqual(compiled.criteria["opening"].model_dump(), before["criteria"]["opening"])
        self.assertEqual(compiled.facts_and_disclosure, before["facts_and_disclosure"])
        self.assertEqual(set(compiled.resource_pack.resources), {"calgary_cambridge"})
        self.assertEqual(data, before)

    def test_missing_or_stale_approval_is_rejected(self):
        data = mapped_station()
        with self.assertRaisesRegex(ValueError, "Missing educator"):
            compile_release(data, {})
        stale = approval_for("calgary_cambridge")
        stale["calgary_cambridge"]["resource_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "different resource"):
            compile_release(data, stale)

    def test_calibration_study_cannot_supply_scoring_requirements(self):
        with self.assertRaisesRegex(ValueError, "Calibration studies"):
            compile_release(mapped_station("gcrs_2014"), approval_for("gcrs_2014"))

    def test_tampering_with_frozen_summary_invalidates_approval(self):
        compiled = compile_release(mapped_station(), approval_for("calgary_cambridge")).model_dump()
        compiled["resource_pack"]["resources"]["calgary_cambridge"]["resource"]["summary"] = "Altered summary"
        with self.assertRaises(ValueError):
            Release.model_validate(compiled)

    def test_resource_context_reaches_all_three_passes(self):
        snapshot = station()
        snapshot["release"] = compile_release(mapped_station(), approval_for("calgary_cambridge")).model_dump()
        with patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")), \
             patch("grader.assessment.llm.complete_json", side_effect=outputs()) as provider, \
             patch("grader.assessment.store.log_assessment_stage"):
            report = assess(snapshot)
        self.assertEqual(report["status"], "assessed")
        expected = research_pack()["sources"]["calgary_cambridge"]
        for args in provider.call_args_list:
            resource_pack = json.loads(args.args[0][1]["content"])["station"]["resource_pack"]
            self.assertEqual(resource_pack["resources"]["calgary_cambridge"]["resource"], expected)
        self.assertEqual(report["source_mappings"]["opening"][0]["url"], expected["url"])
        self.assertIn("resource_pack_sha256", report)

    def test_pinned_resource_is_captured_without_catalog_lookup(self):
        import hashlib
        import os
        import tempfile
        from pathlib import Path
        from grader.assessment import capture

        release = compile_release(mapped_station(), approval_for("calgary_cambridge"))
        raw = release.model_dump_json().encode()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "release.json"
            path.write_bytes(raw)
            metadata = {key: getattr(release, key) for key in
                        ("case_id", "case_version", "persona_id", "persona_version")}
            metadata["assessment_release_sha256"] = hashlib.sha256(raw).hexdigest()
            with patch.dict(os.environ, ASSESSMENT_RELEASE_FILE=str(path)), \
                 patch("grader.assessment.llm.text_model", return_value=("openai", "test-model")):
                captured = capture(metadata)
        self.assertEqual(captured["release"]["resource_pack"], release.resource_pack.model_dump())
