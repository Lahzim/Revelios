import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from eval.patient_behavior import prepare, summarize
from eval.test_patient_behavior import conversation


class PatientBehaviorCliTests(unittest.TestCase):
    def test_cli_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, sheet, report = root/'source.json', root/'review.json', root/'report.json'
            source.write_text(json.dumps(conversation()), encoding='utf-8')
            base = [sys.executable, '-m', 'eval.patient_behavior']
            prepare_command = base + ['prepare', '--conversation', str(source), '--output', str(sheet)]
            subprocess.run(prepare_command, check=True, capture_output=True, text=True)
            again = subprocess.run(prepare_command, capture_output=True, text=True)
            self.assertNotEqual(again.returncode, 0)
            subprocess.run(base + ['report', '--conversation', str(source), '--review', str(sheet),
                                   '--output', str(report)], check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(report.read_text())['student_turn_taking']['unreviewed'], 1)

    def test_case_reference_requires_source_id_and_hash(self):
        source = conversation()
        sheet = prepare(source)
        sheet['reviewer'] = 'Reviewer'
        review = next(x for x in sheet['reviews'] if x['criterion'] == 'factual_consistency')
        review.update(status='fail', evidence='twenty a day', rationale='Contradicts a case fact.',
                      case_reference={'case_id': 'different', 'case_sha256': 'a'*64,
                                      'reference': 'facts.smoking', 'quote_or_absence_note': 'ten a day'})
        with self.assertRaisesRegex(ValueError, 'does not match'):
            summarize(source, sheet)
        review['case_reference']['case_id'] = 'case'
        review['case_reference']['case_sha256'] = 'invalid'
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            summarize(source, sheet)
        review['case_reference']['case_sha256'] = 'a'*64
        self.assertEqual(summarize(source, sheet)['findings'][0]['case_reference']['reference'], 'facts.smoking')


if __name__ == '__main__':
    unittest.main()
