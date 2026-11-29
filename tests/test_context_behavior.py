import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core


def test_selected_context_reactions_reach_voice_prompt(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'context.sqlite'))
    monkeypatch.setenv('MOCK', '0')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        for persona in ('reserved', 'anxious', 'friendly', 'skeptical'):
            profile = json.loads((core.ROOT / 'personas' / f'{persona}.json').read_text(encoding='utf-8'))
            response = client.post('/sessions', json={'student_id': 'learner', 'persona_id': persona, 'mode': 'voice'})
            assert response.status_code == 200
            assert response.json()['instructions'] == ''
            sid = response.json()['session_id']
            with patch('voice.router.llm.create_call', return_value=('answer-sdp', 'call-test')) as call:
                result = client.post('/voice/realtime', json={'session_id': sid, 'sdp': 'offer-sdp'})
                assert result.status_code == 200
                prompt = call.call_args.args[1]
                for situation, behavior in profile['context_behavior'].items():
                    assert f'- {situation}: {behavior}' in prompt
                assert 'not a script' in prompt
                assert 'it does not need to be visible in every response' in prompt
                assert 'let a resolved concern rest unless something changes' in prompt
                assert 'do not independently assert an unconfirmed diagnosis as established fact' in prompt
                assert profile['conversation_behavior'][2] in prompt
                assert profile['identity']['name'] in prompt
                # agent_tuning (42efeba) replaced "occasionally volunteer one related detail" for the anxious
                # persona with strict selective disclosure for every persona: one detail never licenses another.
                assert 'Occasionally volunteer one known, directly related clinical detail' not in prompt
                assert 'Previously disclosing one detail does not authorize volunteering another' in prompt
                if persona == 'anxious':
                    assert 'do not volunteer additional clinical details even if they are related' in prompt
    store._conn.close()
