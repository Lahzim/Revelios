"""Symptom-focused profile selection cannot assign an illness or default back to general."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from grader.conversation import build_context
from grader.test_pipeline import station


class ChestDiscomfortProfile(unittest.TestCase):
    def test_profile_contains_history_questions_without_assigning_disease(self):
        snapshot = station()
        snapshot["assessment_profile"] = "chest_discomfort"
        context = build_context(snapshot)
        self.assertEqual(len(context.criteria), 11)
        self.assertIn("clinical_triggers_relief", context.criteria)
        self.assertIn("clinical_relevant_history", context.criteria)
        self.assertEqual(context.facts_and_disclosure, [])
        self.assertIn("nice_chest_history", context.reference_context)
        self.assertNotIn("nhlbi_heart_attack", context.reference_context)
        self.assertNotIn("clinical_reasoning", context.criteria)

    def test_cli_honors_the_inputs_selected_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / "input.json", Path(directory) / "prepared.json"
            snapshot = station()
            snapshot.pop("release")
            snapshot["assessment_profile"] = "chest_discomfort"
            source.write_text(json.dumps(snapshot), encoding="utf-8")
            subprocess.run([sys.executable, "-m", "grader.conversation", "--input", str(source),
                            "--output", str(output), "--prepare-only"], check=True,
                           env={**os.environ, "MOCK": "0"}, capture_output=True)
            prepared = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(prepared["assessment_profile"], "chest_discomfort")
            self.assertIn("clinical_characterization", prepared["release"]["criteria"])
