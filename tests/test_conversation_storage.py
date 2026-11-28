import sqlite3

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core


def test_conversation_survives_restart_and_preserves_fragments(tmp_path, monkeypatch):
    database = tmp_path / "sessions.sqlite"
    # Simulate a database created before transcript metadata was introduced.
    db = sqlite3.connect(database)
    db.executescript("""
      CREATE TABLE sessions (id TEXT PRIMARY KEY, student_id TEXT, case_id TEXT, persona_id TEXT,
                             mode TEXT, started_at TEXT DEFAULT (datetime('now')), ended_at TEXT);
      CREATE TABLE turns (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, idx INTEGER,
                          role TEXT, text TEXT, t TEXT DEFAULT (datetime('now')));
      INSERT INTO sessions (id, student_id, case_id, persona_id, mode) VALUES ('old', 'learner', 'case', 'persona', 'voice');
      INSERT INTO turns (session_id, idx, role, text) VALUES ('old', 1, 'student', 'Old question');
    """)
    db.commit()
    db.close()
    monkeypatch.setenv("DB_PATH", str(database))
    monkeypatch.delenv("MEDLEARN_STUDENT_TOKENS", raising=False)
    monkeypatch.setattr(store, "_conn", None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 50000)) as client:
        old = client.get('/sessions/old/conversation').json()
        assert old['messages'][0]['text'] == 'Old question'
        assert old['session']['patient']['name'] is None
        assert old['messages'][0]['recorded_at'].endswith('Z')
        created = client.post('/sessions', json={'student_id':'learner-42', 'case_id':'chest_tightness_draft',
                                                 'persona_id':'anxious', 'mode':'voice'}).json()
        sid = created['session_id']
        assert client.post(f'/sessions/{sid}/turn', json={'text':'Name?', 'turn_idx':1, 'source':'typed',
                          'occurred_at':'2026-11-28T12:34:56Z', 'delivery_status':'final'}).status_code == 200
        assert client.post(f'/sessions/{sid}/patient_turn', json={'text':'James.', 'turn_idx':1, 'source':'voice', 'occurred_at':'2026-11-28T12:34:57Z',
                          'delivery_status':'generated_unverified'}).status_code == 200
        assert client.post(f'/sessions/{sid}/transcript_fragment', json={'text':'A partial response', 'occurred_at':'2026-11-28T12:34:58Z',
                          'role':'patient', 'source':'voice', 'delivery_status':'interrupted'}).status_code == 200
        assert client.post(f'/sessions/{sid}/end', json={'transcript_complete':False}).status_code == 200
        core._SESSIONS.pop(sid)
        conversation = client.get(f'/sessions/{sid}/conversation').json()
        assert conversation['session']['student']['id'] == 'learner-42'
        assert conversation['session']['patient']['name'] == 'James Carter'
        assert conversation['session']['patient']['age'] == 61
        assert 'persona_id' not in conversation['session']['patient']
        assert 'persona_label' not in conversation['session']['patient']
        assert store.get_session_record(sid)['persona_id'] == 'anxious'
        assert conversation['session']['transcript_complete'] is False
        assert conversation['session']['ended_at'].endswith('Z')
        assert [m['text'] for m in conversation['messages']] == ['Name?', 'James.', 'A partial response']
        assert conversation['messages'][0]['occurred_at'] == '2026-11-28T12:34:56.000Z'
        assert conversation['messages'][2]['association_status'] == 'unmatched'
        assert conversation['messages'][2]['delivery_status'] == 'interrupted'
        assert client.get('/students/learner-42/sessions').json()['sessions'][0]['id'] == sid
        assert client.get('/sessions/missing/conversation').status_code == 404
    store._conn.close()
