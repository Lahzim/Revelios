"""Prepare and summarize human review of exported patient conversations, offline."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


CRITERIA = (
    'selective_disclosure', 'factual_consistency', 'unsupported_clinical_detail',
    'response_relevance', 'persona_behavior', 'turn_taking',
)
STATUSES = {'pass', 'fail', 'unable_to_assess', 'unreviewed'}


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def _nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{name} must be a nonempty string')
    return value


def prepare(conversation):
    """Create a review sheet from the app's downloaded format_version=1 export."""
    if not isinstance(conversation, dict) or conversation.get('format_version') != 1:
        raise ValueError('Expected a conversation export with format_version 1')
    session = conversation.get('session')
    messages = conversation.get('messages')
    if not isinstance(session, dict) or not isinstance(messages, list):
        raise ValueError('Export must contain session and messages')
    session_id = _nonempty(session.get('id'), 'session.id')
    seen = set()
    checked = []
    for msg in messages:
        if not isinstance(msg, dict):
            raise ValueError('Each message must be an object')
        mid = msg.get('id')
        if type(mid) is not int or mid <= 0 or mid in seen:
            raise ValueError('Message IDs must be unique positive integers')
        seen.add(mid)
        if msg.get('speaker') not in {'patient', 'student'}:
            raise ValueError(f'Invalid speaker for message {mid}')
        _nonempty(msg.get('text'), f'message {mid} text')
        checked.append(msg)
    if not checked:
        raise ValueError('No messages in export')
    return {
        'format_version': 1,
        'review_type': 'patient_behavior',
        'source_sha256': _digest(conversation),
        'session_id': session_id,
        'provenance': {'case_id': session.get('case_id'), 'patient': session.get('patient'),
                       'started_at': session.get('started_at'), 'mode': session.get('mode'),
                       'transcript_complete': session.get('transcript_complete'),
                       'persona_id': None, 'persona_version': None, 'case_version': None,
                       'model': None, 'prompt_version': None,
                       # How the patient's comfort moved in this conversation (export field, None if off).
                       'comfort': conversation.get('comfort')},
        'reviewer': None,
        'review_notes': None,
        'reviews': [
            {'patient_message_id': msg['id'], 'criterion': criterion, 'status': 'unreviewed',
             'evidence': None, 'context_message_id': None, 'context_evidence': None,
             'rationale': None, 'source_verified': False, 'verification_note': None}
            for msg in checked if msg['speaker'] == 'patient' for criterion in CRITERIA
        ],
        'student_turn_reviews': [
            {'student_message_id': msg['id'], 'status': 'unreviewed', 'rationale': None,
             'source_verified': False, 'verification_note': None}
            for msg in checked if msg['speaker'] == 'student'
        ],
    }


def summarize(conversation, sheet):
    """Validate evidence, then count manually labeled results by reliability."""
    template = prepare(conversation)
    if not isinstance(sheet, dict) or sheet.get('format_version') != 1 or sheet.get('review_type') != 'patient_behavior':
        raise ValueError('Invalid patient behavior review sheet')
    if sheet.get('source_sha256') != template['source_sha256'] or sheet.get('session_id') != template['session_id']:
        raise ValueError('Review sheet does not match the conversation export')
    provenance = sheet.get('provenance')
    if not isinstance(provenance, dict):
        raise ValueError('Review provenance must be an object')
    for field in ('case_id', 'patient', 'started_at', 'mode', 'transcript_complete'):
        if provenance.get(field) != template['provenance'][field]:
            raise ValueError(f'Source provenance does not match export: {field}')
    reviews = sheet.get('reviews')
    if not isinstance(reviews, list):
        raise ValueError('reviews must be an array')
    by_id = {msg['id']: msg for msg in conversation['messages']}
    expected = {(r['patient_message_id'], r['criterion']) for r in template['reviews']}
    seen, counts, findings, reviewed = set(), {c: Counter() for c in CRITERIA}, [], []
    for review in reviews:
        if not isinstance(review, dict):
            raise ValueError('Each review must be an object')
        mid, criterion = review.get('patient_message_id'), review.get('criterion')
        key = (mid, criterion)
        if type(mid) is not int or key not in expected or key in seen:
            raise ValueError('Duplicate or unknown patient message/criterion')
        seen.add(key)
        status = review.get('status')
        if status not in STATUSES:
            raise ValueError(f'Invalid review status for message {mid}')
        verified = review.get('source_verified')
        if type(verified) is not bool:
            raise ValueError('source_verified must be true or false')
        if verified:
            _nonempty(review.get('verification_note'), 'verification_note')
        if status in {'pass', 'fail'}:
            _nonempty(sheet.get('reviewer'), 'reviewer')
            _nonempty(review.get('rationale'), 'rationale')
        evidence = review.get('evidence')
        if status == 'fail':
            _nonempty(evidence, 'failure evidence')
            if evidence not in by_id[mid]['text']:
                raise ValueError(f'Failure evidence not found in patient message {mid}')
        elif evidence is not None and (not isinstance(evidence, str) or not evidence or evidence not in by_id[mid]['text']):
            raise ValueError(f'Evidence not found in patient message {mid}')
        context_id, context_quote = review.get('context_message_id'), review.get('context_evidence')
        if (context_id is None) != (context_quote is None):
            raise ValueError('Context message and quote must be supplied together')
        if context_id is not None:
            if type(context_id) is not int or context_id not in by_id or by_id[context_id]['speaker'] != 'student':
                raise ValueError('Context must reference a student message')
            if not isinstance(context_quote, str) or not context_quote or context_quote not in by_id[context_id]['text']:
                raise ValueError('Context quote not found in student message')
            ids = [item['id'] for item in conversation['messages']]
            if ids.index(context_id) >= ids.index(mid):
                raise ValueError('Context message must precede the patient message')
        if status in {'pass', 'fail'} and criterion in {'selective_disclosure', 'response_relevance'} and context_id is None:
            raise ValueError(f'{criterion} {"failure" if status == "fail" else "pass"} requires the relevant student context')
        prior_id, prior_quote = review.get('prior_patient_message_id'), review.get('prior_patient_evidence')
        if (prior_id is None) != (prior_quote is None):
            raise ValueError('Prior patient message and quote must be supplied together')
        if prior_id is not None:
            if type(prior_id) is not int or prior_id not in by_id or by_id[prior_id]['speaker'] != 'patient':
                raise ValueError('Prior patient evidence must reference a patient message')
            if not isinstance(prior_quote, str) or not prior_quote or prior_quote not in by_id[prior_id]['text']:
                raise ValueError('Prior patient quote not found')
            ids = [item['id'] for item in conversation['messages']]
            if ids.index(prior_id) >= ids.index(mid):
                raise ValueError('Prior patient message must precede the reviewed message')
        case_reference = review.get('case_reference')
        if case_reference is not None:
            if not isinstance(case_reference, dict):
                raise ValueError('case_reference must be an object')
            for field in ('case_id', 'case_sha256', 'reference', 'quote_or_absence_note'):
                _nonempty(case_reference.get(field), f'case_reference.{field}')
            digest = case_reference['case_sha256']
            if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                raise ValueError('case_reference.case_sha256 must be a lowercase SHA-256 digest')
            if case_reference['case_id'] != template['provenance']['case_id']:
                raise ValueError('Case reference does not match the exported case ID')
        if status == 'fail' and criterion == 'factual_consistency' and prior_id is None and case_reference is None:
            raise ValueError('Factual consistency failure requires prior patient or case evidence')
        msg = by_id[mid]
        # Typed/final/matched is an exact stored text turn. Voice or uncertain association
        # requires a reviewer to verify the relevant source before treating a result as confirmed.
        confirmed = verified or (msg.get('source') == 'typed' and msg.get('delivery_status') == 'final'
                                 and msg.get('association_status') == 'matched')
        if context_id is not None and not verified:
            context = by_id[context_id]
            confirmed = confirmed and context.get('source') == 'typed' and context.get('delivery_status') == 'final' and context.get('association_status') == 'matched'
        if prior_id is not None and not verified:
            prior = by_id[prior_id]
            confirmed = confirmed and prior.get('source') == 'typed' and prior.get('delivery_status') == 'final' and prior.get('association_status') == 'matched'
        if criterion == 'turn_taking' and not verified:
            confirmed = False  # Text and event arrival do not establish spoken timing.
        if criterion in {'selective_disclosure', 'factual_consistency', 'response_relevance'} and not verified:
            preceding = conversation['messages'][:next(i for i, m in enumerate(conversation['messages']) if m['id'] == mid)]
            confirmed = confirmed and all(m.get('source') == 'typed' and m.get('delivery_status') == 'final'
                                          and m.get('association_status') == 'matched' for m in preceding)
        bucket = f'{status}_{"confirmed" if confirmed else "provisional"}' if status in {'pass', 'fail'} else status
        counts[criterion][bucket] += 1
        if status in {'pass', 'fail'}:
            item = {'patient_message_id': mid, 'criterion': criterion, 'status': status,
                    'reliability': 'confirmed' if confirmed else 'provisional', 'evidence': evidence,
                    'context_message_id': context_id, 'context_evidence': context_quote,
                    'prior_patient_message_id': prior_id, 'prior_patient_evidence': prior_quote,
                    'case_reference': case_reference, 'rationale': review['rationale'],
                    'source_verified': verified, 'verification_note': review.get('verification_note')}
            reviewed.append(item)
            if status == 'fail':
                findings.append(item)
    if seen != expected:
        raise ValueError('Review sheet must include every patient message and criterion')
    # Older review sheets lack opportunity rows. Preserve them as unreviewed, never as successes.
    student_reviews = sheet.get('student_turn_reviews', template['student_turn_reviews'])
    if not isinstance(student_reviews, list):
        raise ValueError('student_turn_reviews must be an array')
    expected_students = {r['student_message_id'] for r in template['student_turn_reviews']}
    student_seen, student_counts, student_reviewed = set(), Counter(), []
    for review in student_reviews:
        if not isinstance(review, dict):
            raise ValueError('Each student turn review must be an object')
        sid = review.get('student_message_id')
        if type(sid) is not int or sid not in expected_students or sid in student_seen:
            raise ValueError('Duplicate or unknown student turn review')
        student_seen.add(sid)
        status = review.get('status')
        if status not in STATUSES:
            raise ValueError('Invalid student turn review status')
        verified = review.get('source_verified')
        if type(verified) is not bool:
            raise ValueError('source_verified must be true or false')
        if verified:
            _nonempty(review.get('verification_note'), 'verification_note')
        if status in {'pass', 'fail'}:
            _nonempty(sheet.get('reviewer'), 'reviewer')
            _nonempty(review.get('rationale'), 'rationale')
        bucket = f'{status}_{"confirmed" if verified else "provisional"}' if status in {'pass', 'fail'} else status
        student_counts[bucket] += 1
        if status in {'pass', 'fail'}:
            student_reviewed.append({'student_message_id': sid, 'status': status,
                                     'reliability': 'confirmed' if verified else 'provisional',
                                     'rationale': review['rationale'], 'source_verified': verified,
                                     'verification_note': review.get('verification_note')})
    if student_seen != expected_students:
        raise ValueError('Review sheet must include every student turn')
    labels = ('pass_confirmed', 'fail_confirmed', 'pass_provisional', 'fail_provisional', 'unable_to_assess', 'unreviewed')
    return {'format_version': 1, 'review_type': 'patient_behavior', 'session_id': template['session_id'],
            'source_sha256': template['source_sha256'], 'review_sha256': _digest(sheet), 'provenance': provenance,
            'reviewer': sheet.get('reviewer'), 'patient_messages': len(expected) // len(CRITERIA),
            'review_notes': sheet.get('review_notes'),
            'counts': {c: {key: counts[c][key] for key in labels} for c in CRITERIA},
            'student_turn_taking': {key: student_counts[key] for key in labels},
            'reviewed': reviewed, 'student_turn_reviews': student_reviewed, 'findings': findings,
            'limitations': ['Manual annotations; no automatic evaluation or model calls.',
                            'Confirmed refers to the transcript source, not medical truth or reviewer accuracy.',
                            'Provisional labels use unverified or interrupted transcript evidence.',
                            'Reviewer-supplied version metadata and case references are not independently verified.',
                            'A missing transcript is not proof that the patient did not respond.',
                            'No outcome can be inferred from unreviewed or unable-to-assess labels.',
                            'Turn timing and clinical truth require independent evidence.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('prepare', 'report'):
        cmd = sub.add_parser(name)
        cmd.add_argument('--conversation', type=Path, required=True)
        cmd.add_argument('--output', type=Path, required=True)
        if name == 'report':
            cmd.add_argument('--review', type=Path, required=True)
    args = parser.parse_args()
    try:
        conversation = json.loads(args.conversation.read_text(encoding='utf-8'))
        result = prepare(conversation) if args.command == 'prepare' else summarize(
            conversation, json.loads(args.review.read_text(encoding='utf-8')))
        # Never overwrite a conversation, review sheet, or previous report.
        with args.output.open('x', encoding='utf-8') as output:
            json.dump(result, output, indent=2, ensure_ascii=False)
            output.write('\n')
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        parser.exit(2, f'Patient behavior evaluation failed: {exc}\n')


if __name__ == '__main__':
    main()
