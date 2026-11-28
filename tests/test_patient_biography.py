from unittest.mock import patch

from fastapi.testclient import TestClient

import engine
from app.main import app
from db import store
from engine import core


def test_personas_and_text_use_their_private_biographies(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'test.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    case = engine.load_case()
    assert {'home', 'family', 'work', 'leisure', 'basketball', 'what_matters'} <= case['everyday_background'].keys()
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1)) as client:
        for persona in ('reserved', 'anxious'):
            response = client.post('/sessions', json={'student_id':'learner', 'persona_id':persona, 'mode':'text'}).json()
            sid = response['session_id']
            voice_prompt = core.patient_instructions(sid)
            assert response['instructions'] == ''
            patient_case = core.get_session(sid)['case']
            for detail in patient_case['everyday_background'].values():
                assert detail in voice_prompt
                assert detail not in str(response)
            with patch('engine.core.llm.complete', return_value='Yes, I have children.') as model:
                assert client.post(f'/sessions/{sid}/text_turn', json={'text':'Do you have children?'}).status_code == 200
                assert model.call_args.args[0][0]['content'] == voice_prompt
    store._conn.close()
