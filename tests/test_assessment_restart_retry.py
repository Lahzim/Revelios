from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
from threading import Barrier, Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store
from engine import core
from grader import router
from grader.assessment import fingerprint


def client_for(tmp_path, monkeypatch):
    monkeypatch.setenv('DB_PATH',str(tmp_path / 'test.sqlite'))
    monkeypatch.setenv('MOCK','1')
    monkeypatch.delenv('MEDLEARN_STUDENT_TOKENS',raising=False)
    monkeypatch.setattr(store,'_conn',None)
    return TestClient(app,base_url='http://127.0.0.1',client=('127.0.0.1',1234),raise_server_exceptions=False)


def unavailable(_snapshot):
    return {'status':'unable_to_assess','reason_codes':['provider_unavailable']}


def test_retry_after_restart_uses_frozen_snapshot_and_original_submission(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        body={'diagnosis':'original hypothesis','reflection':{'next_question':'original reflection'}}
        with patch('grader.router.assess',side_effect=unavailable):
            assert client.post(f'/sessions/{sid}/end',json=body).status_code==503
        snapshot=store.get_assessment_input(sid)
        assert snapshot['end_request']=={'diagnosis':body['diagnosis'],'reflection':body['reflection']}
        core._SESSIONS.pop(sid)
        with patch('grader.router.capture',side_effect=AssertionError('must not recapture')), \
             patch('grader.router.assess',return_value={'status':'unable_to_assess','reason_codes':[]}) as assess:
            result=client.post(f'/sessions/{sid}/end',json={})
        assert result.status_code==200
        assert assess.call_args.args[0]==snapshot
        report=result.json()
        assert report['diagnosis_given']==body['diagnosis'] and report['reflection']==body['reflection']
        assert report['submission_details_source']=='frozen_snapshot'
        assert report['voice_cleanup']=='unavailable'
        assert store.get_assessment_input(sid)==snapshot
    store._conn.close()


def test_late_incomplete_signal_is_conservative_without_mutating_snapshot(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'text'}).json()['session_id']
        with patch('grader.router.assess',side_effect=unavailable):
            assert client.post(f'/sessions/{sid}/end',json={}).status_code==503
        frozen=store.get_assessment_input(sid)
        with patch('grader.router.capture',side_effect=AssertionError('must reuse snapshot')), \
             patch('grader.router.assess',return_value={'status':'unable_to_assess','reason_codes':['incomplete_transcript'],'input_sha256':'temporary'}) as assess:
            result=client.post(f'/sessions/{sid}/end',json={'transcript_complete':False})
        assert result.status_code==200
        assert assess.call_args.args[0]['transcript_complete'] is False
        assert result.json()['transcript_complete'] is False
        assert result.json()['input_sha256']==fingerprint(frozen)
        assert store.get_assessment_input(sid)==frozen
    store._conn.close()


def test_stale_report_update_preserves_cleanup_and_raw_assessment(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        core.get_session(sid)['call_pending']=True
        assert client.post(f'/sessions/{sid}/end',json={}).json()['voice_cleanup']=='pending'
        stale=store.get_report(sid)
        store.update_voice_cleanup(sid,'requested')
        result=router._mark_incomplete(sid,stale,router.EndIn(transcript_complete=False))
        assert result['voice_cleanup']=='requested' and result['transcript_complete'] is False
        barrier=Barrier(2)
        def mark():
            barrier.wait()
            store.mark_report_incomplete(sid)
        def cleanup():
            barrier.wait()
            store.update_voice_cleanup(sid,'requested')
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(mark),pool.submit(cleanup)]
            for future in futures: future.result(timeout=5)
        assert store.get_report(sid)['voice_cleanup']=='requested'
        assert store.get_report(sid)['transcript_complete'] is False
    store._conn.close()


def test_incomplete_update_waits_for_another_sqlite_writer(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'voice'}).json()['session_id']
        core.get_session(sid)['call_pending']=True
        assert client.post(f'/sessions/{sid}/end',json={}).json()['voice_cleanup']=='pending'
        other=sqlite3.connect(str(tmp_path / 'test.sqlite'),timeout=5)
        other.execute('BEGIN IMMEDIATE')
        report=json.loads(other.execute('SELECT json FROM reports WHERE session_id = ?',(sid,)).fetchone()[0])
        report['voice_cleanup']='requested'
        other.execute('UPDATE reports SET json = ? WHERE session_id = ?',(json.dumps(report),sid))
        started=Event()
        def mark():
            started.set()
            return store.mark_report_incomplete(sid)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(mark)
            assert started.wait(5)
            other.commit()
            result=future.result(timeout=5)
        other.close()
        assert result['voice_cleanup']=='requested' and result['transcript_complete'] is False
    store._conn.close()


def test_retry_does_not_run_model_for_stale_snapshot(tmp_path,monkeypatch):
    with client_for(tmp_path,monkeypatch) as client:
        sid=client.post('/sessions',json={'mode':'text'}).json()['session_id']
        with patch('grader.router.assess',side_effect=unavailable):
            assert client.post(f'/sessions/{sid}/end',json={}).status_code==503
        frozen=store.get_assessment_input(sid)
        assert client.post(f'/sessions/{sid}/transcript_recovery',json={'role':'student','text':'recovered','event_id':'late'}).status_code==200
        core._SESSIONS.pop(sid)
        with patch('grader.router.assess',return_value={'status':'unable_to_assess','reason_codes':['incomplete_transcript']}) as assess:
            result=client.post(f'/sessions/{sid}/end',json={})
        assert result.status_code==200
        assert assess.call_args.args[0]['transcript_complete'] is False
        assert result.json()['status']=='unable_to_assess'
        assert 'transcript_changed_after_assessment' in result.json()['reason_codes']
        assert store.get_assessment_input(sid)==frozen
    store._conn.close()
