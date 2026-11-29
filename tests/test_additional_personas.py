from unittest.mock import patch

from fastapi.testclient import TestClient

import engine
from app.main import app
from db import store
from engine import core


def test_new_personas_share_case_and_reach_realtime(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'test.sqlite'))
    monkeypatch.setenv('MOCK', '0')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    case = engine.load_case()
    prompts = []
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        for persona, label, name, age in [('friendly', 'Friendly and sociable', 'Michael Bennett', 26),
                                          ('skeptical', 'Skeptical and questioning', 'Robert Hayes', 17)]:
            response = client.post('/sessions', json={'student_id':'student', 'persona_id':persona, 'mode':'voice'})
            assert response.status_code == 200
            sid = response.json()['session_id']
            assert response.json()['instructions'] == ''
            record = store.get_session_record(sid)
            assert record['patient_name'] == name
            assert record['patient_age'] == age
            assert record['persona_id'] == persona and record['persona_label'] == label
            with patch('voice.router.llm.create_call', return_value=('answer-sdp','call-test')) as create_call:
                result = client.post('/voice/realtime', json={'session_id':sid,'sdp':'offer-sdp'})
                assert result.status_code == 200
                prompt = create_call.call_args.args[1]
                assert f'Your name is {name}; you are {age}.' in prompt
                assert create_call.call_args.args[2] == response.json()['voice']
                assert case['facts']['complaint']['text'] in prompt
                assert core.get_session(sid)['case']['facts']['smoking']['text'] in prompt
                assert core.get_session(sid)['case']['everyday_background']['family'] in prompt
                prompts.append(prompt)
            with patch('grader.router.llm.hangup_call', return_value=True):
                assert client.post(f'/sessions/{sid}/end', json={}).status_code == 200
    assert 'friendly, open and good-natured' in prompts[0]
    assert 'direct, independent and mildly skeptical' in prompts[1]
    assert prompts[0] != prompts[1]
    store._conn.close()
