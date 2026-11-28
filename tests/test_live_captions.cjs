const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const code=fs.readFileSync(path.join(__dirname,'../voice/demo.html'),'utf8').split('<script>')[1].split('</script>')[0];
class Element {
  constructor(){this.children=[];this.dataset={};this.textContent='';this.value='';this.disabled=false;this.parent=null}
  append(x){x.parent=this;this.children.push(x)} prepend(x){x.parent=this;this.children.unshift(x)}
  insertBefore(x,n){x.parent=this;let i=this.children.indexOf(n);if(i<0)this.children.push(x);else this.children.splice(i,0,x)}
  replaceChildren(){this.children=[]} remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this)}
}
const nodes=new Map(),writes=[];
const document={getElementById(id){if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)},createElement(){return new Element()}};
const fetch=async(url,opts)=>{if(opts?.body)writes.push({url,body:JSON.parse(opts.body)});return {ok:true,json:async()=>({})}};
const ctx={document,fetch,window:{addEventListener(){}},navigator:{},console,performance:{now:()=>0},setTimeout,clearTimeout,AbortController,AbortSignal,Blob};
vm.runInNewContext(code+'\nglobalThis.testEvent=onEvent;globalThis.testPreview=showStudentPreview;globalThis.patientCaption=patientCaptionEvent;',ctx);
const s={id:'s',posts:Promise.resolve(),incomplete:false,nextTurn:0,currentTurn:0,pendingTurns:[],inputItems:new Map(),earlyTranscripts:new Map(),pendingInputs:new Set(),responseTurns:new Map(),responseText:new Map(),speechStoppedAt:null};
const emit=e=>ctx.testEvent(s,{data:JSON.stringify(e)});
(async()=>{
  emit({type:'input_audio_buffer.speech_started',item_id:'input1'});
  ctx.testPreview(s,'How ');ctx.testPreview(s,'are you?');
  assert.equal(nodes.get('conversation').children[0].textContent,'Student (live): How are you?');
  assert.equal(writes.length,0,'provisional student captions are not saved as final');
  emit({type:'input_audio_buffer.committed',item_id:'input1'});
  emit({type:'conversation.item.input_audio_transcription.completed',item_id:'input1',transcript:'How are you?'});
  emit({type:'response.created',response:{id:'r1'}});
  emit({type:'response.output_audio_transcript.delta',response_id:'r1',delta:'I am fine.'});
  assert.equal(nodes.get('conversation').children.length,1,'generated text is not shown ahead of audio');
  emit({type:'output_audio_buffer.started',response_id:'r1'});
  ctx.patientCaption(s,{type:'conversation.item.input_audio_transcription.delta',item_id:'audio1',delta:'I am '});
  assert.equal(nodes.get('conversation').children[1].textContent,'Patient (live): I am ');
  ctx.patientCaption(s,{type:'conversation.item.input_audio_transcription.delta',item_id:'audio1',delta:'fine.'});
  assert.equal(nodes.get('conversation').children[1].textContent,'Patient (live): I am fine.');
  assert.equal(writes.length,0,'patient output is not saved as complete before response.done');
  emit({type:'response.output_audio_transcript.done',response_id:'r1',transcript:'I am fine.'});
  emit({type:'response.done',response:{id:'r1',status:'completed'}});
  emit({type:'output_audio_buffer.stopped',response_id:'r1'});
  ctx.patientCaption(s,{type:'conversation.item.input_audio_transcription.completed',item_id:'audio1',transcript:'I am fine.'});
  await s.posts;
  assert.deepStrictEqual(nodes.get('conversation').children.map(x=>x.textContent),['Student: How are you?','Patient (audio caption): I am fine.']);
  assert.equal(writes.length,2);assert.equal(writes[1].body.delivery_status,'generated_unverified');
  console.log('PASS: live student preview and incremental patient text reconcile with final saved turns');
})().catch(e=>{console.error(e);process.exitCode=1});
