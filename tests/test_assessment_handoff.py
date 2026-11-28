from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core


def test_voice_stop_preserves_diagnosis_and_reflection(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'handoff.sqlite'))
    monkeypatch.setenv('MOCK', '1')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        sid = client.post('/sessions', json={'student_id': 'learner', 'persona_id': 'patient_02', 'mode': 'voice'}).json()['session_id']
        session = core.get_session(sid)
        session['call_id'] = 'test-call'
        with patch('engine.core.llm.hangup_call', return_value=True) as hangup:
            assert client.post('/voice/stop', json={'session_id': sid}).json()['voice_cleanup'] == 'requested'
            assert client.post('/voice/stop', json={'session_id': sid}).json()['voice_cleanup'] == 'requested'
            hangup.assert_called_once_with('test-call')
        assert not session['closed']
        assert store.get_assessment_input(sid) is None
        assert client.post('/sessions/' + sid + '/turn', json={'text': 'Question', 'turn_idx': 1}).status_code == 200
        body = {'diagnosis': 'working diagnosis', 'reflection': {'went_well': 'listened'}, 'transcript_complete': False}
        report = client.post('/sessions/' + sid + '/end', json=body).json()
        assert report['diagnosis_given'] == 'working diagnosis'
        assert report['reflection'] == {'went_well': 'listened'}
        assert report['transcript_complete'] is False
        assert store.get_assessment_input(sid)['end_request']['diagnosis'] == 'working diagnosis'
    store._conn.close()


def test_failed_voice_stop_can_be_retried(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'retry.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        sid = client.post('/sessions', json={'student_id': 'learner', 'persona_id': 'patient_01', 'mode': 'voice'}).json()['session_id']
        session = core.get_session(sid)
        session['call_id'] = 'test-call'
        with patch('engine.core.llm.hangup_call', side_effect=[False, True]):
            assert client.post('/voice/stop', json={'session_id': sid}).status_code == 503
            assert not session['closed'] and session['call_id'] == 'test-call'
            assert client.post('/voice/stop', json={'session_id': sid}).json()['voice_cleanup'] == 'requested'
        assert session['voice_stopped'] and 'call_id' not in session
    store._conn.close()


def test_stop_during_voice_setup_cleans_up_late_call(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'race.sqlite'))
    monkeypatch.setenv('MOCK', '0')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    started, release = Event(), Event()
    def create_call(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return ('answer', 'late-call')
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        sid = client.post('/sessions', json={'student_id': 'learner', 'persona_id': 'patient_01', 'mode': 'voice'}).json()['session_id']
        with patch('voice.router.llm.create_call', side_effect=create_call), patch('engine.core.llm.hangup_call', return_value=True) as hangup:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(client.post, '/voice/realtime', json={'session_id': sid, 'sdp': 'offer'})
                assert started.wait(5)
                assert client.post('/voice/stop', json={'session_id': sid}).status_code == 503
                release.set()
                assert future.result(timeout=5).status_code == 409
            hangup.assert_called_once_with('late-call')
            assert client.post('/voice/stop', json={'session_id': sid}).json()['voice_cleanup'] == 'requested'
        assert not core.get_session(sid)['closed']
    store._conn.close()
