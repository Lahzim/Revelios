from fastapi.testclient import TestClient

import engine
from app.main import app
from db import store
from engine import core


def test_personas_share_case_background_without_exposing_private_prompt(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'test.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    case = engine.load_case()
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1)) as client:
        for persona in ('reserved', 'anxious'):
            response = client.post('/sessions', json={'student_id':'learner','persona_id':persona}).json()
            prompt = core.patient_instructions(response['session_id'])
            assert response['instructions'] == ''
            patient_case = core.get_session(response['session_id'])['case']
            assert patient_case['everyday_background']['basketball'] in prompt
            assert patient_case['everyday_background']['leisure'] in prompt
            assert patient_case['facts']['smoking']['text'] in prompt
            if persona == 'anxious':
                assert patient_case['everyday_background']['nationality'] in prompt
                assert 'Sarah is American.' in prompt
            assert 'Never tell the student to work it out' in prompt
            assert 'Never narrate how you would respond' in prompt
            assert 'alcohol or drug use' in prompt
            assert 'basketball' not in str(response)
            # Older cases without everyday background still produce a usable prompt.
            without_background = dict(case)
            without_background.pop('everyday_background')
            assert engine.instructions(core.get_session(response['session_id'])['persona'], without_background)
    store._conn.close()
