from fastapi.testclient import TestClient

from app.main import app
from db import store


def test_students_receive_patient_identity_without_persona(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'privacy.sqlite'))
    monkeypatch.setenv('MOCK', '1')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        result = client.post('/sessions', json={'student_id': 'learner', 'persona_id': 'patient_02', 'mode': 'voice'})
        assert result.status_code == 200
        sid = result.json()['session_id']
        record = store.get_session_record(sid)
        assert record['patient_name'] == 'James Carter'
        assert record['persona_label'] == 'Anxious and talkative'
        conversation = client.get(f'/sessions/{sid}/conversation').json()
        assert conversation['session']['patient'] == {'name': 'James Carter', 'age': 61}
        sessions = client.get('/students/learner/sessions').json()['sessions']
        assert 'persona_id' not in sessions[0] and 'persona_label' not in sessions[0]
        report = client.post(f'/sessions/{sid}/end', json={}).json()
        assert 'persona_id' not in report and 'persona_version' not in report
        debrief = client.get(f'/sessions/{sid}/debrief').json()
        assert 'persona_id' not in debrief
    store._conn.close()
