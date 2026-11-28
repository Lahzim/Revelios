const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const code=fs.readFileSync(path.join(__dirname,'../voice/demo.html'),'utf8').split('<script>')[1].split('</script>')[0];
class Element { constructor(){this.children=[];this.dataset={};this.value='';this.disabled=false;this.textContent=''} append(x){this.children.push(x)} prepend(x){this.children.unshift(x)} insertBefore(x,n){const i=this.children.indexOf(n);if(i<0)this.children.push(x);else this.children.splice(i,0,x)} replaceChildren(){this.children=[]} click(){} }
const elements=new Map(),writes=[],memory=new Map();let failures=0;
const document={getElementById(id){if(!elements.has(id))elements.set(id,new Element());return elements.get(id)},createElement(){return new Element()}};
const localStorage={getItem(k){return memory.get(k)||null},setItem(k,v){memory.set(k,v)}};
const fetch=async(url,opts)=>{if(opts?.body){writes.push({url,body:JSON.parse(opts.body)});if(url.endsWith('/patient_turn')&&failures-->0)return {ok:false,status:503,json:async()=>({detail:'offline'})}}else if(url.endsWith('/conversation'))writes.push({url});return {ok:true,json:async()=>({stub:true})}};
const ctx={document,localStorage,fetch,window:{addEventListener(){}},navigator:{},console,performance:{now:()=>1000},setTimeout,clearTimeout,AbortController,AbortSignal,Blob,URL:{createObjectURL:()=>'',revokeObjectURL(){}},crypto:{randomUUID:()=>Math.random().toString()}};
vm.runInNewContext(code+'\nglobalThis.testEvent=onEvent;globalThis.testFinish=finish;globalThis.testQueue=queueRecord;globalThis.setActive=s=>active=s;globalThis.setSelected=id=>lastSessionId=id;',ctx);
function session(id){return {id,ready:true,stopping:false,abort:new AbortController(),posts:Promise.resolve(),incomplete:false,nextTurn:0,currentTurn:0,pendingTurns:[],inputItems:new Map(),earlyTranscripts:new Map(),pendingInputs:new Set(),responseTurns:new Map(),responseText:new Map(),speechStoppedAt:null,dc:{readyState:'open',close(){this.readyState='closed'},send(){}},stream:{getTracks(){return [{stop(){}}]}}};}
function emit(s,e){ctx.testEvent(s,{data:JSON.stringify(e)})}
(async()=>{
  const s=session('session-1');ctx.setActive(s);
  emit(s,{type:'input_audio_buffer.committed',item_id:'input-1'});
  emit(s,{type:'response.created',response:{id:'response-1'}});
  const finishing=ctx.testFinish(s,'Ending');
  ctx.setSelected('session-1');const downloading=elements.get('download').onclick();
  setTimeout(()=>{emit(s,{type:'conversation.item.input_audio_transcription.completed',item_id:'input-1',transcript:'My name?'});emit(s,{type:'response.output_audio_transcript.done',response_id:'response-1',transcript:'David.'});emit(s,{type:'response.done',response:{id:'response-1',status:'completed'}})},100);
  await finishing;
  await downloading;
  assert(writes.find(x=>x.url.endsWith('/turn')&&x.body.text==='My name?'));
  assert(writes.find(x=>x.url.endsWith('/patient_turn')&&x.body.text==='David.'));
  assert(writes.findIndex(x=>x.url.endsWith('/end'))>writes.findIndex(x=>x.url.endsWith('/patient_turn')));
  assert(writes.findIndex(x=>x.url.endsWith('/conversation'))>writes.findIndex(x=>x.url.endsWith('/end')));
  failures=2;const retry=session('session-2');ctx.testQueue(retry,'patient','Retry once',1);await retry.posts;
  const attempts=writes.filter(x=>x.url.includes('session-2/patient_turn'));assert.equal(attempts.length,3);assert(attempts.every(x=>x.body.event_id===attempts[0].body.event_id));
  assert.equal(Object.keys(JSON.parse(memory.get('medlearn-transcript-outbox-v1'))).length,0);
  failures=3;ctx.testQueue(retry,'patient','Recover me',2);await retry.posts;assert.equal(Object.keys(JSON.parse(memory.get('medlearn-transcript-outbox-v1'))).length,1);
  await elements.get('recover').onclick();assert(writes.some(x=>x.url.endsWith('/transcript_recovery')&&x.body.text==='Recover me'));
  assert.equal(Object.keys(JSON.parse(memory.get('medlearn-transcript-outbox-v1'))).length,0);
  ctx.setActive(null);ctx.setSelected('previous');elements.get('student-id').value='different';elements.get('student-id').oninput();assert(elements.get('download').disabled);
  console.log('PASS: drain before end, idempotent retries, outbox recovery, selection clearing');
})().catch(e=>{console.error(e);process.exitCode=1});
