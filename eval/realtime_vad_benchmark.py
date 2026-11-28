"""Compare two VAD modes with prerecorded PCM clips; no raw audio is saved in results."""
import argparse
import asyncio
import audioop
import base64
import json
import os
import statistics
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / '.env')
import engine  # noqa: E402
import llm  # noqa: E402
from db import store  # noqa: E402

CONFIGS = {
    'semantic_high': {'type':'semantic_vad','eagerness':'high','create_response':False,'interrupt_response':True},
    'server_400ms': {'type':'server_vad','threshold':0.5,'prefix_padding_ms':300,'silence_duration_ms':400,
                     'create_response':False,'interrupt_response':True},
}
RATE=24000
FRAME_BYTES=960  # 20 ms of 24 kHz mono PCM16
PREROLL_MS=300


def read_clip(path):
    with wave.open(str(path),'rb') as wav:
        if wav.getnchannels()!=1 or wav.getsampwidth()!=2:
            raise ValueError(f'{path.name} must be mono PCM16')
        pcm=wav.readframes(wav.getnframes())
        if wav.getframerate()!=RATE:
            pcm,_=audioop.ratecv(pcm,2,1,wav.getframerate(),RATE,None)
    voiced=[i for i in range(0,len(pcm),FRAME_BYTES) if audioop.rms(pcm[i:i+FRAME_BYTES],2)>150]
    if not voiced:
        raise ValueError(f'{path.name} has no detectable synthetic speech')
    last_ms=(voiced[-1]+FRAME_BYTES)/48
    return pcm,last_ms


async def wait_event(gateway, connection, expected, timeout=15):
    while True:
        event=await asyncio.wait_for(gateway.receive(connection),timeout)
        if event['type']=='error':
            raise RuntimeError('Realtime rejected an event: '+str(event.get('error',{}).get('code') or event.get('error',{}).get('type') or 'unknown'))
        if event['type']==expected:
            return event


async def run_one(gateway, label, clip_id, pcm, last_ms, instructions):
    result={'condition':label,'clip':clip_id,'status':'started','first_audio_ms':None,'vad_stop_ms':None,
            'speech_end_audio_ms':None,'premature_stop':None,'response_status':None,'usage':None}
    connection=None
    observer=None
    try:
        setup_started=time.perf_counter()
        connection=await gateway.open()
        await wait_event(gateway,connection,'session.created')
        await gateway.send(connection,{'type':'session.update','session':{'type':'realtime','instructions':instructions,
            'output_modalities':['audio'],'max_output_tokens':128,
            'audio':{'input':{'format':{'type':'audio/pcm','rate':RATE},'turn_detection':CONFIGS[label]},
                     'output':{'format':{'type':'audio/pcm','rate':RATE},'voice':'cedar'}}}})
        updated=await wait_event(gateway,connection,'session.updated')
        effective=updated.get('session',{}).get('audio',{}).get('input',{}).get('turn_detection') or {}
        condition_key='eagerness' if label=='semantic_high' else 'silence_duration_ms'
        if (effective.get('type')!=CONFIGS[label]['type'] or effective.get('create_response') is not False
            or effective.get(condition_key)!=CONFIGS[label][condition_key]):
            raise RuntimeError('Realtime did not confirm the requested VAD and manual-response cap')
        result['effective_vad']={key:effective.get(key) for key in ('type','eagerness','silence_duration_ms','create_response','interrupt_response') if effective.get(key) is not None}
        result['setup_ms']=round((time.perf_counter()-setup_started)*1000)
        events={'stop':None,'created':None,'first':None,'end':None,'response_sent':False,'stops':0,'done':None}
        voice_end_at=None
        async def observe():
            while True:
                event=await asyncio.wait_for(gateway.receive(connection),20)
                kind=event['type']
                now=time.perf_counter()
                if kind=='error':
                    raise RuntimeError('Realtime error: '+str(event.get('error',{}).get('code') or event.get('error',{}).get('type') or 'unknown'))
                if kind=='input_audio_buffer.speech_stopped':
                    events['stops']+=1
                    if events['stop'] is None:
                        events['stop']=now
                        events['end']=event.get('audio_end_ms')
                        await gateway.send(connection,{'type':'response.create'})
                        events['response_sent']=True
                elif kind=='response.created':
                    if not events['response_sent']:
                        raise RuntimeError('Unexpected automatic response; stopping to protect the response limit')
                    events['created']=now
                elif kind=='response.output_audio.delta' and events['first'] is None:
                    events['first']=now
                elif kind=='response.done':
                    response=event.get('response',{})
                    events['done']=response
                    return
        observer=asyncio.create_task(observe())
        audio=bytes(PREROLL_MS*48)+pcm
        start=time.perf_counter()
        voice_end_offset=int((PREROLL_MS+last_ms)*48)
        for offset in range(0,len(audio),FRAME_BYTES):
            frame=audio[offset:offset+FRAME_BYTES]
            await gateway.send(connection,{'type':'input_audio_buffer.append','audio':base64.b64encode(frame).decode('ascii')})
            if offset < voice_end_offset <= offset+len(frame):
                voice_end_at=max(time.perf_counter(),start+(offset+len(frame))/48000)
            await asyncio.sleep(max(0,start+(offset+len(frame))/48000-time.perf_counter()))
        # Keep feeding silence until VAD has enough audio to resolve the turn.
        for _ in range(150):
            if observer.done():
                break
            await gateway.send(connection,{'type':'input_audio_buffer.append','audio':base64.b64encode(bytes(FRAME_BYTES)).decode('ascii')})
            await asyncio.sleep(.02)
        await asyncio.wait_for(observer,20)
        response=events['done'] or {}
        result['status']='ok' if events['first'] is not None else 'no_audio'
        result['response_status']=response.get('status')
        result['usage']=response.get('usage')
        result['vad_stop_ms']=round((events['stop']-voice_end_at)*1000) if events['stop'] and voice_end_at else None
        result['first_audio_ms']=round((events['first']-voice_end_at)*1000) if events['first'] and voice_end_at else None
        result['response_created_ms']=round((events['created']-voice_end_at)*1000) if events['created'] and voice_end_at else None
        result['speech_end_audio_ms']=events['end']
        result['premature_stop']=(events['end'] < PREROLL_MS+last_ms-150) if events['end'] is not None else None
        result['stop_events']=events['stops']
    except Exception as exc:
        result['status']='error'
        result['error']=str(exc) if isinstance(exc,(ValueError,RuntimeError)) else type(exc).__name__
    finally:
        if observer is not None:
            if not observer.done():
                observer.cancel()
            try:
                await observer
            except (Exception, asyncio.CancelledError):
                pass
        if connection is not None:
            try:
                await gateway.close_session(connection)
            except Exception as exc:
                result['close_error']=type(exc).__name__
    return result


async def main(args):
    if not args.confirm or args.turns!=10:
        raise SystemExit('This protocol requires --confirm --turns 10 (five paired clips per condition).')
    if not os.getenv('OPENAI_API_KEY'):
        raise SystemExit('OPENAI_API_KEY is missing; no model requests were made.')
    previous=None
    if args.resume:
        try:
            previous=json.loads(Path(args.output).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise SystemExit('Cannot resume without the previous valid results file; no model requests were made.')
        if (previous.get('model') != llm.MODEL or previous.get('response_cap') != args.turns
            or previous.get('configs') != CONFIGS or type(previous.get('responses_requested')) is not int
            or not 0 <= previous['responses_requested'] <= args.turns
            or any(x.get('status')=='error' for x in previous.get('results',[]))):
            raise SystemExit('Prior benchmark state is inconsistent; no model requests were made.')
    clips=[read_clip(Path(args.audio_dir)/f'prompt-{index}.wav') for index in range(1,6)]
    persona=json.loads((ROOT/'personas'/'reserved.json').read_text(encoding='utf-8'))
    instructions=engine.instructions(persona,engine.load_case())
    results=list(previous.get('results',[])) if previous else []
    store.init_db()
    def checkpoint(count):
        # Persist the reserved response before sending it, so a crash cannot silently reset the budget.
        target=Path(args.output)
        partial=target.with_name(target.name+'.partial')
        partial.write_text(json.dumps({'model':llm.MODEL,'response_cap':args.turns,'responses_requested':count,
                                      'configs':CONFIGS,'results':results},indent=2)+'\n',encoding='utf-8')
        os.replace(partial,target)
    gateway=llm.RealtimeBenchmark(confirm=True,max_responses=args.turns,on_response_start=checkpoint)
    plan=[]
    for index in range(1,6):
        order=('semantic_high','server_400ms') if index%2 else ('server_400ms','semantic_high')
        plan.extend((index,label) for label in order)
    if previous:
        gateway.responses_started=previous['responses_requested']
        attempted={(x['clip'],x['condition']) for x in results}
        missing_started=gateway.responses_started-len(results)
        if missing_started not in (0,1):
            raise SystemExit('Cannot safely identify interrupted requests; no new model requests were made.')
        if missing_started:
            interrupted=next(((index,label) for index,label in plan if (index,label) not in attempted),None)
            if interrupted is None:
                raise SystemExit('Prior response count exceeds the plan; no new model requests were made.')
            index,label=interrupted
            results.append({'condition':label,'clip':index,'status':'interrupted_by_operator',
                            'first_audio_ms':None,'vad_stop_ms':None,'speech_end_audio_ms':None,
                            'premature_stop':None,'response_status':None,'usage':None})
        print(f"Resuming with {gateway.responses_started} responses already requested; at most {args.turns-gateway.responses_started} remain.",flush=True)
    try:
        setup_failed=False
        attempted={(x['clip'],x['condition']) for x in results}
        for index,label in plan:
            if (index,label) in attempted:
                continue
            pcm,last_ms=clips[index-1]
            item=await run_one(gateway,label,index,pcm,last_ms,instructions)
            results.append(item)
            print(f"{len(results)}/{args.turns} {label} clip {index}: {item['status']} first_audio_ms={item['first_audio_ms']} premature={item['premature_stop']}",flush=True)
            if item['status']=='error' and 'setup_ms' not in item:
                print('Stopping after a session setup failure; no further requests will be made.',flush=True)
                setup_failed=True
                break
    finally:
        await gateway.close()
        payload={'model':llm.MODEL,'transport':'websocket PCM16; not the app WebRTC path',
                 'response_cap':args.turns,'responses_requested':gateway.responses_started,
                 'protocol':'Matched synthetic clips, paced in realtime; one manually triggered response per detected turn.',
                 'limitations':['Synthetic single voice and quiet audio','No browser or headset playback measurement',
                    'Manual response trigger adds a network round trip',
                    'Only the first VAD segment in each clip is answered; cancelled responses are not reissued',
                    'Input transcription used by the app is not enabled for this benchmark',
                    'Responses are capped at 128 output tokens',
                    'Five samples per condition are exploratory'],
                 'configs':CONFIGS,'results':results}
        for label in CONFIGS:
            subset=[x for x in results if x['condition']==label]
            times=[x['first_audio_ms'] for x in subset if x['first_audio_ms'] is not None
                   and x['first_audio_ms'] >= 0 and x['premature_stop'] is False]
            payload.setdefault('summary',{})[label]={'samples':len(subset),'audio_samples':len(times),
                'median_first_audio_ms':round(statistics.median(times)) if times else None,
                'range_first_audio_ms':[min(times),max(times)] if times else None,
                'completed_audio_samples':sum(x['response_status']=='completed' and x['first_audio_ms'] is not None and x['premature_stop'] is False for x in subset),
                'premature_stops':sum(x['premature_stop'] is True for x in subset),
                'errors':sum(x['status']=='error' for x in subset),
                'interrupted_attempts':sum(x['status']=='interrupted_by_operator' for x in subset)}
        Path(args.output).write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm',action='store_true')
    parser.add_argument('--turns',type=int,required=True)
    parser.add_argument('--resume',action='store_true',help='Continue from an existing results file without exceeding its total response cap')
    parser.add_argument('--audio-dir',required=True)
    parser.add_argument('--output',required=True)
    asyncio.run(main(parser.parse_args()))
