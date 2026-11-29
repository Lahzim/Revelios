from fastapi.testclient import TestClient

import engine
from app.main import app
from db import store
from engine import core


def test_patient_identity_is_consistent_across_prompt_storage_and_aliases(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH', str(tmp_path / 'test.sqlite'))
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS', raising=False)
    monkeypatch.setattr(store, '_conn', None)
    base = engine.load_case()
    choices = [('reserved','reserved_downplayer','David Miller',60),
               ('anxious','anxious_talker','Sarah Carter',40),
               ('friendly','friendly_sociable','Michael Bennett',26),
               ('skeptical','skeptical_questioning','Robert Hayes',17)]
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1',1234)) as client:
        store.start_session('old','learner','chest_tightness_draft','anxious','voice','David Miller',56,'Anxious and talkative')
        for key, alias, name, age in choices:
            for persona in (key, alias):
                response=client.post('/sessions',json={'student_id':'learner','persona_id':persona,'mode':'voice'})
                assert response.status_code == 200
                sid=response.json()['session_id']
                session=core.get_session(sid)
                assert session['case']['identity']['name']==name and session['case']['identity']['age']==age
                assert session['case']['facts']['complaint']==base['facts']['complaint']
                if key == 'anxious':
                    assert session['case']['identity']['gender'] == 'woman'
                    assert 'You are a woman.' in core.patient_instructions(sid)
                    assert 'husband' in session['case']['facts']['reason_for_visit']['text']
                    assert 'wife' not in str(session['case'])
                if key in ('friendly', 'skeptical'):
                    assert 'thirty years' not in session['case']['facts']['smoking']['text']
                prompt=core.patient_instructions(sid)
                assert f'Your name is {name}; you are {age}.' in prompt
                assert 'David' not in prompt or name=='David Miller'
                patient=client.get(f'/sessions/{sid}/conversation').json()['session']['patient']
                assert patient['name']==name and patient['age']==age
        historical=client.get('/sessions/old/conversation').json()['session']['patient']
        assert historical['name']=='David Miller' and historical['age']==56
    assert base['identity']['name']=='David Miller' and base['identity']['age']==56
    store._conn.close()
