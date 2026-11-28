from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core


def setup_client(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'test.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    return TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234), raise_server_exceptions=False)


def test_draft_promotion_and_stale_recovery(tmp_path, monkeypatch):
    with setup_client(tmp_path, monkeypatch) as client:
        sid = client.post('/sessions', json={}).json()['session_id']
        endpoint = f'/sessions/{sid}/transcript_recovery'
        draft = {'role':'patient','text':'My chest','event_id':'r1','delivery_status':'unverified',
                 'turn_idx':1,'association_status':'matched'}
        assert client.post(endpoint, json=draft).status_code == 200
        longer = dict(draft, text='My chest is tight', turn_idx=None, association_status='unmatched')
        assert client.post(endpoint, json=longer).status_code == 200
        assert client.post(endpoint, json=draft).status_code == 200
        msg = client.get(f'/sessions/{sid}/conversation').json()['messages'][0]
        assert msg['text'] == longer['text'] and msg['turn_index'] == 1 and msg['association_status'] == 'matched'
        assert client.post(endpoint, json=dict(draft,text='An unrelated response')).status_code == 409
        final = dict(draft,text=longer['text'],delivery_status='interrupted')
        assert client.post(endpoint,json=final).status_code == 200
        assert client.post(endpoint,json=draft).status_code == 200
        msg = client.get(f'/sessions/{sid}/conversation').json()['messages'][0]
        assert msg['delivery_status'] == 'interrupted' and msg['text'] == longer['text']
    store._conn.close()


def test_stale_text_retry_rejected_before_model_call(tmp_path, monkeypatch):
    with setup_client(tmp_path, monkeypatch) as client:
        sid = client.post('/sessions', json={'mode':'text'}).json()['session_id']
        first={'text':'First question?','event_id':'first'}
        with patch('engine.core.llm.complete',side_effect=RuntimeError('offline')):
            assert client.post(f'/sessions/{sid}/text_turn',json=first).status_code == 500
        with patch('engine.core.llm.complete',return_value='Second answer'):
            assert client.post(f'/sessions/{sid}/text_turn',json={'text':'Second question?','event_id':'second'}).status_code == 200
        with patch('engine.core.llm.complete') as model:
            response=client.post(f'/sessions/{sid}/text_turn',json=first)
            assert response.status_code == 409
            assert 'later turns' in response.json()['detail']
            model.assert_not_called()
        assert [t['text'] for t in store.get_turns(sid)] == ['First question?','Second question?','Second answer']
    store._conn.close()


def test_closure_is_idempotent_and_recovery_still_works(tmp_path, monkeypatch):
    with setup_client(tmp_path, monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'text'}).json()['session_id']
        assert client.post(f'/sessions/{sid}/end',json={'transcript_complete':False,'diagnosis':'original'}).status_code == 200
        for route,body in [('turn',{'text':'late'}),('patient_turn',{'text':'late'}),
                           ('transcript_fragment',{'text':'late','role':'student'}),('text_turn',{'text':'late'})]:
            assert client.post(f'/sessions/{sid}/{route}',json=body).status_code == 409
        report=client.post(f'/sessions/{sid}/end',json={}).json()
        assert report['transcript_complete'] is False and report['diagnosis_given'] == 'original'
        assert client.post(f'/sessions/{sid}/transcript_recovery',json={'text':'recovered','role':'student','event_id':'late-1'}).status_code == 200
        assert client.get(f'/sessions/{sid}/conversation').json()['messages'][0]['text'] == 'recovered'
        core._SESSIONS.pop(sid)
        assert client.post(f'/sessions/{sid}/end',json={}).json()['transcript_complete'] is False
        sid2=client.post('/sessions',json={'mode':'text'}).json()['session_id']
        assert client.post(f'/sessions/{sid2}/end',json={}).json()['transcript_complete'] is None
        assert client.post(f'/sessions/{sid2}/end',json={'transcript_complete':False}).json()['transcript_complete'] is False
        assert client.post(f'/sessions/{sid2}/end',json={'transcript_complete':True}).json()['transcript_complete'] is False
    store._conn.close()
