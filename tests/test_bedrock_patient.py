import json
import subprocess

from fastapi.testclient import TestClient

from app.main import app
from db import store
import llm


def test_text_patient_reaches_bedrock_and_saves_turns(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'bedrock.sqlite'))
    monkeypatch.setenv('MOCK', '0')
    monkeypatch.setenv('PATIENT_LLM_PROVIDER', 'bedrock')
    monkeypatch.setenv('AWS_REGION', 'eu-central-1')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    logged = []
    original_log = store.log_llm_call
    def log_call(*args):
        logged.append(args)
        return original_log(*args)
    monkeypatch.setattr(store, 'log_llm_call', log_call)
    requests = []
    def fake_run(args, **kwargs):
        request_path = args[args.index('--cli-input-json') + 1].removeprefix('file://')
        with open(request_path, encoding='utf-8') as request_file:
            body = json.load(request_file)
        requests.append((args, kwargs, body))
        return subprocess.CompletedProcess(args, 0, json.dumps({'output': {'message': {'content': [{'text': 'Yes, I do.'}]}}, 'stopReason': 'end_turn', 'usage': {'inputTokens': 123, 'outputTokens': 7}}), '')
    monkeypatch.setattr(llm.subprocess, 'run', fake_run)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        sid = client.post('/sessions', json={'student_id': 'test', 'persona_id': 'patient_02', 'mode': 'text'}).json()['session_id']
        payload = {'text': 'Do you smoke?', 'event_id': 'question-1'}
        result = client.post(f'/sessions/{sid}/text_turn', json=payload)
        assert result.status_code == 200 and result.json()['patient_text'] == 'Yes, I do.'
        assert client.post(f'/sessions/{sid}/text_turn', json=payload).json()['patient_text'] == 'Yes, I do.'
        assert len(requests) == 1
        args, kwargs, body = requests[0]
        assert body['modelId'] == 'eu.anthropic.claude-haiku-5-5'
        assert 'Your name is Sarah Carter; you are 40.' in body['system'][0]['text']
        assert body['messages'] == [{'role': 'user', 'content': [{'text': 'Do you smoke?'}]}]
        assert body['additionalModelRequestFields']['thinking']['type'] == 'disabled'
        assert 'temperature' not in body['inferenceConfig']
        assert kwargs['env']['AWS_MAX_ATTEMPTS'] == '1'
        assert any(x.startswith('file://') for x in args) and not any('Do you smoke?' in x for x in args)
        turns = store.get_turns(sid)
        assert [(t['role'], t['text']) for t in turns] == [('student', 'Do you smoke?'), ('patient', 'Yes, I do.')]
        assert logged[0][:6] == (sid, 'patient', 'bedrock', 'eu.anthropic.claude-haiku-5-5', 123, 7)
    store._conn.close()


def test_bedrock_errors_are_safe_and_question_can_be_retried(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'retry.sqlite'))
    monkeypatch.setenv('MOCK', '0')
    monkeypatch.setenv('PATIENT_LLM_PROVIDER', 'bedrock')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    attempts = []
    def fake_run(args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            return subprocess.CompletedProcess(args, 1, '', 'AccessDeniedException: sensitive details')
        return subprocess.CompletedProcess(args, 0, json.dumps({'output': {'message': {'content': [{'text': 'Yes.'}]}}, 'stopReason': 'end_turn', 'usage': {}}), '')
    monkeypatch.setattr(llm.subprocess, 'run', fake_run)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234)) as client:
        sid = client.post('/sessions', json={'student_id': 'test', 'persona_id': 'patient_01', 'mode': 'text'}).json()['session_id']
        payload = {'text': 'Do you smoke?', 'event_id': 'question-1'}
        failed = client.post(f'/sessions/{sid}/text_turn', json=payload)
        assert failed.status_code == 502 and 'denied' in failed.json()['detail']
        assert 'sensitive details' not in failed.text
        assert client.post(f'/sessions/{sid}/text_turn', json=payload).json()['patient_text'] == 'Yes.'
        assert len(store.get_turns(sid)) == 2
    store._conn.close()
