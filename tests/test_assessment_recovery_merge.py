from fastapi.testclient import TestClient

from app.main import app
from db import store


def test_recovery_after_assessment_invalidates_scores_but_preserves_frozen_input(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'test.sqlite'))
    monkeypatch.setenv('MOCK', '1')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        sid = client.post('/sessions', json={'student_id':'learner','mode':'text'}).json()['session_id']
        first = {'text':'Hello', 'turn_idx':1, 'event_id':'first', 'source':'typed', 'delivery_status':'final'}
        assert client.post(f'/sessions/{sid}/turn', json=first).status_code == 200
        assert client.post(f'/sessions/{sid}/patient_turn', json={'text':'Hello','turn_idx':1,'event_id':'reply',
                           'source':'typed','delivery_status':'final'}).status_code == 200
        assert client.post(f'/sessions/{sid}/end', json={}).status_code == 200
        snapshot = store.get_assessment_input(sid)
        report = store.get_report(sid)
        report.update(status='assessed', mock=False, transcript_complete=True,
                      criteria={'opening': {'status':'rated','score':2,'rationale':'ok','question_turn_id':1,'evidence':[]}},
                      strengths=[{'criterion':'opening','text':'strong','evidence':[]}], actions=[], diagnosis_claims=[])
        store.save_report(sid, report)
        assert client.post(f'/sessions/{sid}/transcript_recovery', json={**first,'role':'student'}).status_code == 200
        assert store.get_report(sid)['criteria']['opening']['score'] == 2
        assert client.post(f'/sessions/{sid}/transcript_recovery', json={'role':'student','text':'Recovered',
                           'turn_idx':2,'event_id':'recovered'}).status_code == 200
        safe = store.get_report(sid)
        assert safe['status'] == 'unable_to_assess'
        assert safe['transcript_complete'] is False
        assert safe['criteria']['opening']['score'] is None
        assert safe['strengths'] == []
        assert 'transcript_changed_after_assessment' in safe['reason_codes']
        assert store.get_assessment_input(sid) == snapshot
        assert client.get(f'/sessions/{sid}/conversation').json()['session']['transcript_complete'] is False
        assert client.post(f'/sessions/{sid}/end', json={}).json()['criteria']['opening']['score'] is None
    store._conn.close()
