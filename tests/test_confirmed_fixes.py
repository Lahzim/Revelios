from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store


def test_promote_draft_reject_collision_preserve_dialogue_order(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'data.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1200)) as client:
        sid = client.post('/sessions', json={'student_id':'student'}).json()['session_id']
        draft = {'role':'patient','text':'My chest', 'event_id':'response-1', 'delivery_status':'unverified',
                 'association_status':'unmatched','occurred_at':'2026-11-28T10:00:01Z'}
        assert client.post(f'/sessions/{sid}/transcript_recovery',json=draft).status_code == 200
        final = {'text':'My chest feels tight','turn_idx':1,'event_id':'response-1',
                 'delivery_status':'generated_unverified','association_status':'matched',
                 'occurred_at':'2026-11-28T10:00:02Z'}
        assert client.post(f'/sessions/{sid}/patient_turn',json=final).status_code == 200
        assert client.post(f'/sessions/{sid}/patient_turn',json=final).status_code == 200
        changed = dict(final, text='Entirely unrelated')
        assert client.post(f'/sessions/{sid}/patient_turn',json=changed).status_code == 409
        student = {'text':'What happened?','turn_idx':1,'event_id':'student-1',
                   'occurred_at':'2026-11-28T10:00:03Z'}
        assert client.post(f'/sessions/{sid}/turn',json=student).status_code == 200
        messages = client.get(f'/sessions/{sid}/conversation').json()['messages']
        assert [(m['speaker'],m['text']) for m in messages] == [('student','What happened?'),('patient','My chest feels tight')]
    store._conn.close()


def test_text_retry_reuses_response(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH',str(tmp_path / 'data.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS',raising=False)
    monkeypatch.setattr(store,'_conn',None)
    with TestClient(app,base_url='http://127.0.0.1',client=('127.0.0.1',1234)) as client:
        sid=client.post('/sessions',json={'mode':'text'}).json()['session_id']
        body={'text':'Do you smoke?','event_id':'stable-id'}
        with patch('engine.core.llm.complete',side_effect=['Yes.','No.']) as model:
            first=client.post(f'/sessions/{sid}/text_turn',json=body).json()
            second=client.post(f'/sessions/{sid}/text_turn',json=body).json()
        assert first['patient_text'] == second['patient_text'] == 'Yes.'
        assert model.call_count == 1
        assert [m['text'] for m in store.get_turns(sid)] == ['Do you smoke?','Yes.']
    store._conn.close()


def test_local_access_rejects_rebound_host_and_origin(tmp_path,monkeypatch):
    monkeypatch.setenv('DB_PATH',str(tmp_path / 'data.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS',raising=False)
    monkeypatch.setattr(store,'_conn',None)
    with TestClient(app,base_url='http://127.0.0.1:8000',client=('127.0.0.1',1234)) as client:
        assert client.post('/sessions',json={},headers={'host':'attacker.example:8000'}).status_code == 403
        assert client.post('/sessions',json={},headers={'origin':'http://attacker.example:8000'}).status_code == 403
        assert client.post('/sessions',json={},headers={'origin':'http://127.0.0.1:8000'}).status_code == 200
    store._conn.close()
