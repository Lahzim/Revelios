import os
import subprocess
import sys
from pathlib import Path

import llm


def test_realtime_model_default_and_override():
    root = Path(llm.__file__).parent
    env = os.environ.copy()
    env.pop('OPENAI_REALTIME_MODEL', None)
    command = [sys.executable, '-c', 'import llm; print(llm.MODEL)']
    assert subprocess.check_output(command, cwd=root, env=env, text=True).strip() == 'gpt-realtime-2.1'
    env['OPENAI_REALTIME_MODEL'] = 'gpt-realtime-2.1-mini'
    assert subprocess.check_output(command, cwd=root, env=env, text=True).strip() == 'gpt-realtime-2.1-mini'


def test_realtime_call_uses_selected_model(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    monkeypatch.setattr(llm, 'MODEL', 'gpt-realtime-2.1-mini')
    observed = []
    class Response:
        headers = {'Location': '/calls/test-call'}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return b'answer-sdp'
    def fake_open(request, timeout):
        observed.append(request.data.decode())
        return Response()
    monkeypatch.setattr(llm.urllib.request, 'urlopen', fake_open)
    assert llm.create_call('offer-sdp', 'patient instructions', 'cedar', include_call_id=True) == ('answer-sdp', 'test-call')
    assert '"model": "gpt-realtime-2.1-mini"' in observed[0]
