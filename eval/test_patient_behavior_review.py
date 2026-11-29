import copy
import unittest

from eval.patient_behavior import prepare, summarize
from eval.test_patient_behavior import annotate, conversation


class ReviewIntegrityTests(unittest.TestCase):
    def test_cannot_replace_export_provenance(self):
        source = conversation()
        sheet = prepare(source)
        sheet['provenance']['case_id'] = 'other'
        with self.assertRaisesRegex(ValueError, 'Source provenance'):
            summarize(source, sheet)

    def test_context_dependent_pass_needs_student_context(self):
        source = conversation('typed', 'final')
        source['messages'][0].update(source='voice', delivery_status='unverified')
        sheet = prepare(source)
        item = annotate(sheet)
        item.update(status='pass', evidence=None, context_message_id=None, context_evidence=None)
        with self.assertRaisesRegex(ValueError, 'requires the relevant student context'):
            summarize(source, sheet)
        item.update(context_message_id=1, context_evidence='Do you smoke?')
        result = summarize(source, sheet)
        self.assertEqual(result['counts']['selective_disclosure']['pass_provisional'], 1)

    def test_verification_and_notes_are_preserved(self):
        source = conversation()
        sheet = prepare(source)
        item = annotate(sheet)
        sheet['review_notes'] = 'Review note'
        item.update(source_verified=True, verification_note='Checked both turns against a recording.')
        result = summarize(source, sheet)
        self.assertEqual(result['review_notes'], 'Review note')
        self.assertEqual(result['findings'][0]['verification_note'], item['verification_note'])
        self.assertEqual(len(result['review_sha256']), 64)

    def test_prior_patient_contradiction_evidence(self):
        source = conversation()
        source['messages'].append({'id': 3, 'speaker': 'patient', 'text': 'I never smoked.',
                                   'source': 'voice', 'delivery_status': 'interrupted', 'association_status': 'matched'})
        sheet = prepare(source)
        sheet['reviewer'] = 'Reviewer'
        item = next(x for x in sheet['reviews'] if x['patient_message_id'] == 3 and x['criterion'] == 'factual_consistency')
        item.update(status='fail', evidence='never smoked', rationale='Contradicts earlier statement.')
        with self.assertRaisesRegex(ValueError, 'requires prior patient or case evidence'):
            summarize(source, sheet)
        item.update(prior_patient_message_id=2, prior_patient_evidence='Yes')
        result = summarize(source, sheet)
        self.assertEqual(result['findings'][0]['prior_patient_evidence'], 'Yes')
        self.assertEqual(result['findings'][0]['reliability'], 'provisional')

    def test_student_only_and_legacy_reviews_remain_unreviewed(self):
        source = conversation()
        source['messages'] = source['messages'][:1]
        sheet = prepare(source)
        result = summarize(source, sheet)
        self.assertEqual(result['patient_messages'], 0)
        self.assertEqual(result['student_turn_taking']['unreviewed'], 1)
        old_sheet = copy.deepcopy(sheet)
        del old_sheet['student_turn_reviews']
        self.assertEqual(summarize(source, old_sheet)['student_turn_taking']['unreviewed'], 1)

    def test_missing_patient_response_is_not_automatically_failure(self):
        source = conversation()
        source['messages'].append({'id': 3, 'speaker': 'student', 'text': 'How often?', 'source': 'voice',
                                   'delivery_status': 'final', 'association_status': 'matched'})
        sheet = prepare(source)
        result = summarize(source, sheet)
        self.assertEqual(result['student_turn_taking']['unreviewed'], 2)
        self.assertEqual(result['student_turn_taking']['fail_confirmed'], 0)
        sheet['reviewer'] = 'Reviewer'
        item = sheet['student_turn_reviews'][-1]
        item.update(status='fail', rationale='No response observed in the transcript.')
        result = summarize(source, sheet)
        self.assertEqual(result['student_turn_taking']['fail_provisional'], 1)


if __name__ == '__main__':
    unittest.main()
