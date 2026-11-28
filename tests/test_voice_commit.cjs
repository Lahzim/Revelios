const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const code=fs.readFileSync(path.join(__dirname,'../voice/demo.html'),'utf8').split('<script>')[1].split('</script>')[0];
class Element {constructor(){this.children=[];this.dataset={};this.value='';this.disabled=false;this.textContent=''}append(x){this.children.push(x)}prepend(x){this.children.unshift(x)}insertBefore(x,n){this.children.push(x)}replaceChildren(){this.children=[]}}
const elements=new Map(),writes=[],memory=new Map();
const document={getElementById(id){if(!elements.has(id))elements.set(id,new Element());return elements.get(id)},createElement(){return new Element()}};
const localStorage={getItem(k){return memory.get(k)||null},setItem(k,v){memory.set(k,v)}};
const fetch=async(url,opts)=>{if(opts?.body)writes.push({url,body:JSON.parse(opts.body)});return {ok:true,json:async()=>({stub:true})}};
const ctx={document,localStorage,fetch,window:{addEventListener(){}},navigator:{},console,performance:{now:()=>1000},setTimeout,clearTimeout,AbortController,AbortSignal,Blob,crypto:{randomUUID:()=>Math.random().toString()}};
vm.runInNewContext(code+'\nglobalThis.testEvent=onEvent;globalThis.testFinish=finish;globalThis.setActive=s=>active=s;',ctx);
function session(id){return {id,ready:true,stopping:false,abort:new AbortController(),posts:Promise.resolve(),incomplete:false,nextTurn:0,currentTurn:0,pendingTurns:[],inputItems:new Map(),earlyTranscripts:new Map(),pendingInputs:new Set(),responseTurns:new Map(),responseText:new Map(),speechStoppedAt:null,dc:{readyState:'open',close(){this.readyState='closed'},send(){}},stream:{getTracks(){return [{stop(){}}]}}};}
function emit(s,e){ctx.testEvent(s,{data:JSON.stringify(e)})}
(async()=>{
  const s=session('delayed');ctx.setActive(s);emit(s,{type:'input_audio_buffer.speech_started'});
  emit(s,{type:'response.output_audio_transcript.delta',response_id:'draft',delta:'Partial'});
  await elements.get('recover').onclick();
  assert(!writes.some(x=>x.url.includes('/transcript_recovery')),'recovery must not promote active drafts');
  s.responseText.clear();
  const ending=ctx.testFinish(s,'End');
  setTimeout(()=>{emit(s,{type:'input_audio_buffer.committed',item_id:'input'});emit(s,{type:'conversation.item.input_audio_transcription.completed',item_id:'input',transcript:'Final words'});emit(s,{type:'response.created',response:{id:'response'}});emit(s,{type:'response.output_audio_transcript.done',response_id:'response',transcript:'Yes.'});emit(s,{type:'response.done',response:{id:'response',status:'completed'}})},1100);
  await ending;
  assert(writes.some(x=>x.url.includes('/delayed/turn')&&x.body.text==='Final words'));
  assert.equal(writes.find(x=>x.url==='/sessions/delayed/end').body.transcript_complete,null);
  const missing=session('missing');ctx.setActive(missing);emit(missing,{type:'input_audio_buffer.speech_started'});await ctx.testFinish(missing,'End');
  assert.equal(writes.find(x=>x.url==='/sessions/missing/end').body.transcript_complete,false);
  console.log('PASS: recovery blocked during session; delayed commit retained; missing commit marked incomplete');
})().catch(e=>{console.error(e);process.exitCode=1});
