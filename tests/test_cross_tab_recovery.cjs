const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync('voice/demo.html','utf8'), code=html.split('<script>')[1].split('</script>')[0], memory=new Map();
const storage={get length(){return memory.size},key:i=>[...memory.keys()][i]??null,getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v),removeItem:k=>memory.delete(k)};
let resolveRecovery,revision=0;const recoveryWait=new Promise(r=>resolveRecovery=r);
const ok={ok:true,json:async()=>({})};
function tab(fetch){class E{constructor(){this.children=[];this.value='';this.dataset={};this.disabled=false}prepend(x){this.children.unshift(x)}append(x){this.children.push(x)}insertBefore(x){this.children.push(x)}replaceChildren(){this.children=[]}}
 const els=new Map(),document={getElementById:id=>{if(!els.has(id))els.set(id,new E());return els.get(id)},createElement:()=>new E()};
 const c={document,localStorage:storage,fetch,window:{addEventListener(){}},navigator:{},AbortSignal,AbortController,setTimeout,clearTimeout,Blob,console,performance:{now:()=>0},crypto:{randomUUID:()=>String(++revision)}};
 vm.runInNewContext(code+'\nglobalThis.emitEvent=onEvent;globalThis.setActive=s=>active=s;',c);return {c,els};}
const A=tab(async url=>url.includes('patient_turn')?{ok:false,status:500,json:async()=>({detail:'offline'})}:ok);
const B=tab(async url=>url.includes('transcript_recovery')?await recoveryWait:ok);
const s={id:'s',posts:Promise.resolve(),incomplete:false,pendingTurns:[],responseTurns:new Map([['r',1]]),responseText:new Map(),inputItems:new Map(),earlyTranscripts:new Map(),pendingInputs:new Set(),speechStoppedAt:null};
function emit(e){A.c.emitEvent(s,{data:JSON.stringify(e)})}
(async()=>{A.c.setActive(s);emit({type:'response.output_audio_transcript.delta',response_id:'r',delta:'My chest'});
 const recovering=B.els.get('recover').onclick();await Promise.resolve();await Promise.resolve();
 emit({type:'response.output_audio_transcript.delta',response_id:'r',delta:' is tight'});
 emit({type:'response.done',response:{id:'r',status:'completed'}});await s.posts;
 resolveRecovery(ok);await recovering;
 const entries=[...memory.entries()].filter(([k])=>k.startsWith('medlearn-transcript-entry-v2:')).map(([,v])=>JSON.parse(v));
 assert(entries.some(x=>x.body.text==='My chest is tight'),'newer failed outbox entry must remain after old recovery is acknowledged');
 assert(!entries.some(x=>x.body.text==='My chest'),'acknowledged older revision should be removed');
 console.log('PASS: another tab acknowledging an old draft cannot delete the newer failed transcript');
})().catch(e=>{console.error(e);process.exitCode=1});
