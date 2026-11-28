from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core
from grader.assessment import assess
from grader.test_pipeline import station


def client_for(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH',str(tmp_path / 'test.sqlite'))
    monkeypatch.setenv('MOCK','1')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS',raising=False)
    monkeypatch.setattr(store,'_conn',None)
    return TestClient(app,base_url='http://127.0.0.1',client=('127.0.0.1',1234),raise_server_exceptions=False)


def test_frozen_voice_metadata_gates_unverified_or_interrupted_output(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch):
        store.start_session('test','learner','test','test','voice')
        store.log_turn('test',1,'student','Question',source='voice',delivery_status='final',association_status='matched')
        store.log_turn('test',1,'patient','Partial response',source='voice',delivery_status='interrupted',association_status='matched')
        context=station()
        context.pop('turns')
        context['mode']='voice'
        snapshot=store.freeze_assessment('test',context)
        patient=snapshot['turns'][1]
        assert patient['source']=='voice' and patient['delivery_status']=='interrupted' and patient['association_status']=='matched'
        with patch('grader.assessment.llm.complete_json') as model:
            result=assess(snapshot)
            assert result['status']=='unable_to_assess'
            assert 'unreliable_transcription' in result['reason_codes']
            assert all(card['score'] is None for card in result['criteria'].values())
            model.assert_not_called()
        patient['delivery_status']='generated_unverified'
        with patch('grader.assessment.llm.complete_json') as model:
            assert 'unreliable_transcription' in assess(snapshot)['reason_codes']
            model.assert_not_called()
        patient.update(source=None,delivery_status=None,association_status=None)
        snapshot.pop('mode')  # Older frozen snapshots did not contain mode or reliability fields.
        with patch('grader.assessment.llm.complete_json') as model:
            assert 'unreliable_transcription' in assess(snapshot)['reason_codes']
            model.assert_not_called()
    store._conn.close()


def test_legacy_stored_assessment_withholds_scores_without_rewriting_snapshot(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch):
        store.start_session('legacy','learner','test','test','text')
        store.log_turn('legacy',1,'student','Question')
        store.log_turn('legacy',1,'patient','Answer')
        context=station()
        context.pop('turns')
        snapshot=store.freeze_assessment('legacy',context)
        report={'session_id':'legacy','status':'assessed','transcript_complete':None,
                'criteria':{'opening':{'status':'rated','score':2,'rationale':'ok','question_turn_id':1,'evidence':[]}},
                'strengths':[],'actions':[],'diagnosis_claims':[],'reason_codes':[]}
        store.save_report('legacy',report)
        safe=store.get_report('legacy')
        assert safe['status']=='unable_to_assess' and safe['criteria']['opening']['score'] is None
        assert safe['transcript_complete'] is None  # Unverified does not mean proven incomplete.
        assert 'unreliable_transcription' in safe['reason_codes']
        assert store.get_assessment_input('legacy')==snapshot
        assert '"score": 2' in store._query('SELECT json FROM reports WHERE session_id = ?',('legacy',))[0]['json']
    store._conn.close()


def test_capture_failure_hangs_up_and_later_end_can_finish(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        session=core.get_session(sid)
        session['call_id']='call_test'
        with patch('grader.router.capture',side_effect=RuntimeError('snapshot failed')), patch('engine.core.llm.hangup_call',return_value=True) as hangup:
            assert client.post(f'/sessions/{sid}/end',json={}).status_code==500
            hangup.assert_called_once_with('call_test')
            assert session.get('call_id') is None
        assert client.post(f'/sessions/{sid}/end',json={}).status_code==200
    store._conn.close()


def test_failed_hangup_retains_id_and_completed_report_allows_retry(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        session=core.get_session(sid)
        session['call_id']='call_test'
        with patch('engine.core.llm.hangup_call',side_effect=[False,True]) as hangup:
            first=client.post(f'/sessions/{sid}/end',json={}).json()
            assert first['voice_cleanup']=='failed' and session['call_id']=='call_test'
            second=client.post(f'/sessions/{sid}/end',json={}).json()
            assert second['voice_cleanup']=='requested' and session.get('call_id') is None
            assert hangup.call_count==2
    store._conn.close()


def test_lease_failure_does_not_prevent_hangup(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        core.get_session(sid)['call_id']='call_test'
        with patch('grader.router.store.claim_assessment',return_value=None), patch('engine.core.llm.hangup_call',return_value=True) as hangup:
            assert client.post(f'/sessions/{sid}/end',json={}).status_code==409
            hangup.assert_called_once_with('call_test')
    store._conn.close()


def test_late_call_hangup_failure_is_retryable_after_report(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        monkeypatch.setenv('MOCK','0')
        entered,release=Event(),Event()
        def pending(*args,**kwargs):
            entered.set()
            assert release.wait(5)
            return 'answer','late_call'
        with patch('voice.router.llm.create_call',side_effect=pending), patch('engine.core.llm.hangup_call',side_effect=[False,True]) as hangup:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future=pool.submit(client.post,'/voice/realtime',json={'session_id':sid,'sdp':'offer'})
                assert entered.wait(5)
                monkeypatch.setenv('MOCK','1')
                assert client.post(f'/sessions/{sid}/end',json={}).json()['voice_cleanup']=='pending'
                release.set()
                assert future.result(timeout=5).status_code==409
            assert core.get_session(sid)['call_id']=='late_call'
            assert store.get_report(sid)['voice_cleanup']=='failed'
            assert client.post(f'/sessions/{sid}/end',json={}).json()['voice_cleanup']=='requested'
            assert hangup.call_count==2
    store._conn.close()
