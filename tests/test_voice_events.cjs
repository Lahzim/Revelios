const fs = require('fs'), vm = require('vm'), assert = require('assert'), path = require('path');
const html = fs.readFileSync(path.join(__dirname,'../voice/demo.html'),'utf8');
const code = html.split('<script>')[1].split('</script>')[0];
class Element {
  constructor(){ this.children=[]; this.dataset={}; this.textContent=''; this.disabled=false; this.value=''; }
  append(x){ this.children.push(x); }
  prepend(x){ this.children.unshift(x); }
  insertBefore(x,next){ const i=this.children.indexOf(next); if(i<0)this.children.push(x);else this.children.splice(i,0,x); }
  replaceChildren(){ this.children=[]; }
  addEventListener(){}
}
const elements = new Map(), writes=[]; let failPatient=false;
const document = {getElementById(id){if(!elements.has(id))elements.set(id,new Element());return elements.get(id)},createElement(){return new Element()}};
const fetch = async (url,opts)=>{if(opts?.body)writes.push({url,body:JSON.parse(opts.body)});if(failPatient&&url.endsWith('/patient_turn'))return {ok:false,status:500,json:async()=>({detail:'save failed'})};return {ok:true,json:async()=>({ok:true,stub:true})}};
const ctx={document,fetch,window:{addEventListener(){}},navigator:{},console,performance:{now:()=>1000},setTimeout,clearTimeout,AbortController,AbortSignal,Blob};
vm.runInNewContext(code+'\nglobalThis.onEventForTest=onEvent;globalThis.finishForTest=finish;globalThis.captionForTest=patientCaptionEvent;',ctx);
const s={id:'s',abort:new AbortController(),posts:Promise.resolve(),incomplete:false,nextTurn:0,currentTurn:0,pendingTurns:[],inputItems:new Map(),earlyTranscripts:new Map(),pendingInputs:new Set(),responseTurns:new Map(),responseText:new Map(),speechStoppedAt:null};
function emit(x){ctx.onEventForTest(s,{data:JSON.stringify(x)})}
emit({type:'input_audio_buffer.committed',item_id:'input1'});
emit({type:'response.created',response:{id:'response1'}});
emit({type:'response.output_audio_transcript.done',response_id:'response1',transcript:'David.'});
emit({type:'response.done',response:{id:'response1',status:'completed'}});
emit({type:'output_audio_buffer.started',response_id:'response1'});
ctx.captionForTest(s,{type:'conversation.item.input_audio_transcription.delta',item_id:'audio1',delta:'David.'});
emit({type:'output_audio_buffer.stopped',response_id:'response1'});
ctx.captionForTest(s,{type:'conversation.item.input_audio_transcription.completed',item_id:'audio1',transcript:'David.'});
emit({type:'conversation.item.input_audio_transcription.completed',item_id:'input1',transcript:'Your name?'});
s.posts.then(async()=>{
  assert.deepStrictEqual(writes.map(x=>x.body.turn_idx),[1,1]);
  assert.deepStrictEqual(elements.get('conversation').children.map(x=>x.textContent),['Student: Your name?','Patient (audio caption): David.']);
  assert.strictEqual(s.incomplete,false);
  console.log('PASS: late student transcript is displayed and recorded with the correct turn');
  failPatient=true;
  emit({type:'input_audio_buffer.committed',item_id:'input2'});
  emit({type:'conversation.item.input_audio_transcription.completed',item_id:'input2',transcript:'Do you smoke?'});
  emit({type:'response.created',response:{id:'response2'}});
  emit({type:'response.output_audio_transcript.done',response_id:'response2',transcript:'Yes.'});
  emit({type:'response.done',response:{id:'response2',status:'completed'}});
  await s.posts;
  assert.strictEqual(s.incomplete,true);
  await ctx.finishForTest(s,'Session ended.');
  const ending=writes.find(x=>x.url.endsWith('/end'));
  assert.strictEqual(ending.body.transcript_complete,false);
  assert(elements.get('log').children.some(x=>x.textContent.includes('transcript is incomplete')));
  console.log('PASS: failed transcript storage is reported as incomplete');
  const s2={id:'other',abort:new AbortController(),posts:Promise.resolve(),incomplete:false,nextTurn:0,currentTurn:0,pendingTurns:[],inputItems:new Map(),earlyTranscripts:new Map(),pendingInputs:new Set(),responseTurns:new Map(),responseText:new Map(),speechStoppedAt:null};
  const emit2=x=>ctx.onEventForTest(s2,{data:JSON.stringify(x)});
  emit2({type:'input_audio_buffer.committed',item_id:'a'});
  emit2({type:'input_audio_buffer.committed',item_id:'b'});
  emit2({type:'response.created',response:{id:'uncertain'}});
  emit2({type:'response.output_audio_transcript.done',response_id:'uncertain',transcript:'Uncertain response.'});
  emit2({type:'response.done',response:{id:'uncertain',status:'completed'}});
  await s2.posts;
  assert.strictEqual(s2.incomplete,true);
  assert(!writes.some(x=>x.url.includes('/other/patient_turn')));
  console.log('PASS: ambiguous overlapping response is not saved as a matched answer');
}).catch(e=>{console.error(e);process.exitCode=1});
