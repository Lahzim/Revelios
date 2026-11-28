import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core


def test_recovery_order_idempotency_and_auth(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'data.sqlite'))
    monkeypatch.setenv('MEDLEARN_STUDENT_TOKENS', json.dumps({'alice':'a-strong-token-for-alice', 'bob':'a-strong-token-for-bob'}))
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234), raise_server_exceptions=False) as client:
        alice={'X-Medlearn-Token':'a-strong-token-for-alice'}
        bob={'X-Medlearn-Token':'a-strong-token-for-bob'}
        assert client.post('/sessions', json={'student_id':'alice'}).status_code == 403
        sid=client.post('/sessions', json={'student_id':'alice'}, headers=alice).json()['session_id']
        assert client.get('/students/alice/sessions', headers=bob).status_code == 403
        assert client.get(f'/sessions/{sid}/conversation', headers=bob).status_code == 403
        assert client.get(f'/sessions/{sid}/events', headers=bob).status_code == 403
        assert client.get('/students/alice/progress', headers=bob).status_code == 403
        assert client.post(f'/sessions/{sid}/end', json={}, headers=bob).status_code == 403
        messages=[('first','2026-11-28T10:00:00Z',1),('middle','2026-11-28T10:00:01Z',None),('last','2026-11-28T10:00:02Z',2)]
        for text,timestamp,idx in (messages[0],messages[2],messages[1]):
            body={'role':'student','text':text,'turn_idx':idx,'occurred_at':timestamp,'event_id':text,
                  'association_status':'matched' if idx else 'unmatched','source':'voice'}
            assert client.post(f'/sessions/{sid}/transcript_recovery',json=body,headers=alice).status_code == 200
            assert client.post(f'/sessions/{sid}/transcript_recovery',json=body,headers=alice).status_code == 200
        core._SESSIONS.pop(sid)
        body={'role':'patient','text':'after restart','event_id':'after-restart','source':'voice'}
        assert client.post(f'/sessions/{sid}/transcript_recovery',json=body,headers=alice).status_code == 200
        result=client.get(f'/sessions/{sid}/conversation',headers=alice).json()
        assert [m['text'] for m in result['messages'][:3]] == ['first','middle','last']
        assert len(result['messages']) == 4
        assert 'transcript event' in result['timestamp_note']
    store._conn.close()


def test_text_question_is_saved_before_model_failure(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'data.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234), raise_server_exceptions=False) as client:
        sid=client.post('/sessions',json={'mode':'text'}).json()['session_id']
        body={'text':'Do you smoke?','event_id':'question-1'}
        with patch('engine.core.llm.complete',side_effect=RuntimeError('provider down')):
            assert client.post(f'/sessions/{sid}/text_turn',json=body).status_code == 500
        assert [t['text'] for t in store.get_turns(sid)] == ['Do you smoke?']
        with patch('engine.core.llm.complete',return_value='Yes.'):
            assert client.post(f'/sessions/{sid}/text_turn',json=body).status_code == 200
        assert [t['text'] for t in store.get_turns(sid)] == ['Do you smoke?', 'Yes.']
    store._conn.close()


def test_remote_access_requires_configuration(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'data.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, client=('203.0.113.5', 1234)) as client:
        assert client.post('/sessions',json={}).status_code == 403
        assert client.get('/students/alice/sessions').status_code == 403
    store._conn.close()
