from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
import llm


def test_live_caption_secret_is_short_lived_and_transcription_only(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    create = Mock(return_value=SimpleNamespace(value='test-ephemeral'))
    client = SimpleNamespace(realtime=SimpleNamespace(client_secrets=SimpleNamespace(create=create)))
    with patch('openai.OpenAI', return_value=client):
        assert llm.create_live_transcription_secret() == 'test-ephemeral'
    call = create.call_args.kwargs
    assert call['expires_after'] == {'anchor': 'created_at', 'seconds': 60}
    assert call['session']['type'] == 'transcription'
    assert call['session']['audio']['input']['transcription']['model'] == 'gpt-live-transcribe'
    assert call['session']['audio']['input']['turn_detection'] is None


def test_caption_secret_requires_active_authorized_voice_session(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'captions.sqlite'))
    monkeypatch.setenv('MOCK', '0')
    monkeypatch.setenv('MEDLEARN_STUDENT_TOKENS', '{"learner":"test-token-at-least-16"}')
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        headers = {'X-Medlearn-Token': 'test-token-at-least-16'}
        sid = client.post('/sessions', json={'student_id': 'learner', 'persona_id': 'patient_01', 'mode': 'voice'}, headers=headers).json()['session_id']
        assert client.post('/voice/caption-secret', json={'session_id': sid}).status_code == 403
        with patch('llm.create_live_transcription_secret', return_value='temporary-test-token') as create:
            response = client.post('/voice/caption-secret', json={'session_id': sid}, headers=headers)
            assert response.json() == {'client_secret': 'temporary-test-token'}
            assert client.post('/voice/caption-secret', json={'session_id': sid}, headers=headers).status_code == 409
            patient = client.post('/voice/caption-secret', json={'session_id': sid, 'speaker': 'patient'}, headers=headers)
            assert patient.json() == {'client_secret': 'temporary-test-token'}
            assert client.post('/voice/caption-secret', json={'session_id': sid, 'speaker': 'patient'}, headers=headers).status_code == 409
            assert client.post('/voice/caption-secret', json={'session_id': sid, 'speaker': 'other'}, headers=headers).status_code == 422
            assert create.call_count == 2
        text_id = client.post('/sessions', json={'student_id': 'learner', 'mode': 'text'}, headers=headers).json()['session_id']
        assert client.post('/voice/caption-secret', json={'session_id': text_id}, headers=headers).status_code == 409
    store._conn.close()
