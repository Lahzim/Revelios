import copy
import unittest

from eval.patient_behavior import CRITERIA, prepare, summarize


def conversation(source='voice', delivery='generated_unverified', association='matched'):
    return {'format_version': 1, 'session': {'id': 'session-1', 'case_id': 'case', 'mode': 'voice'},
            'messages': [
                {'id': 1, 'speaker': 'student', 'text': 'Do you smoke?', 'source': 'typed',
                 'delivery_status': 'final', 'association_status': 'matched'},
                {'id': 2, 'speaker': 'patient', 'text': 'Yes, twenty a day.', 'source': source,
                 'delivery_status': delivery, 'association_status': association},
            ]}


def annotate(sheet):
    sheet['reviewer'] = 'Reviewer'
    item = next(item for item in sheet['reviews'] if item['criterion'] == 'selective_disclosure')
    item.update(status='fail', evidence='twenty a day', context_message_id=1, context_evidence='Do you smoke?',
                rationale='Quantity was not requested.')
    return item


class PatientBehaviorTests(unittest.TestCase):
    def test_unreviewed_is_not_success(self):
        sample = conversation()
        result = summarize(sample, prepare(sample))
        for criterion in CRITERIA:
            self.assertEqual(result['counts'][criterion]['unreviewed'], 1)
            self.assertEqual(result['counts'][criterion]['pass_confirmed'], 0)
        self.assertEqual(result['findings'], [])

    def test_unverified_voice_finding_is_provisional(self):
        sample = conversation()
        sheet = prepare(sample)
        annotate(sheet)
        report = summarize(sample, sheet)
        self.assertEqual(report['counts']['selective_disclosure']['fail_provisional'], 1)
        self.assertEqual(report['findings'][0]['context_evidence'], 'Do you smoke?')
        self.assertEqual(report['counts']['selective_disclosure']['fail_confirmed'], 0)

    def test_matched_final_typed_finding_is_confirmed(self):
        sample = conversation('typed', 'final')
        sheet = prepare(sample)
        annotate(sheet)
        self.assertEqual(summarize(sample, sheet)['counts']['selective_disclosure']['fail_confirmed'], 1)

    def test_independent_verification_requires_note(self):
        sample = conversation()
        sheet = prepare(sample)
        item = annotate(sheet)
        item['source_verified'] = True
        with self.assertRaisesRegex(ValueError, 'verification_note'):
            summarize(sample, sheet)
        item['verification_note'] = 'Compared both turns with a separately retained audio recording.'
        self.assertEqual(summarize(sample, sheet)['counts']['selective_disclosure']['fail_confirmed'], 1)

    def test_fails_closed_on_mismatched_evidence_and_changed_source(self):
        sample = conversation()
        sheet = prepare(sample)
        item = annotate(sheet)
        item['evidence'] = 'a pack a day'
        with self.assertRaisesRegex(ValueError, 'not found'):
            summarize(sample, sheet)
        item['evidence'] = 'twenty a day'
        changed = copy.deepcopy(sample)
        changed['messages'][1]['text'] = 'Yes.'
        with self.assertRaisesRegex(ValueError, 'does not match'):
            summarize(changed, sheet)

    def test_context_must_be_an_earlier_student_message(self):
        sample = conversation()
        sheet = prepare(sample)
        item = annotate(sheet)
        item['context_message_id'] = None
        item['context_evidence'] = None
        with self.assertRaisesRegex(ValueError, 'requires the relevant student context'):
            summarize(sample, sheet)
        item['context_message_id'] = 2
        item['context_evidence'] = 'Yes'
        with self.assertRaisesRegex(ValueError, 'student message'):
            summarize(sample, sheet)

    def test_duplicates_and_missing_reviews_are_rejected(self):
        sample = conversation()
        sheet = prepare(sample)
        sheet['reviews'].pop()
        with self.assertRaisesRegex(ValueError, 'every patient message'):
            summarize(sample, sheet)
        sheet = prepare(sample)
        sheet['reviews'].append(copy.deepcopy(sheet['reviews'][0]))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            summarize(sample, sheet)


if __name__ == '__main__':
    unittest.main()
