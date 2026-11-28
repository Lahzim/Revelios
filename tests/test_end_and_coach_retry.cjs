const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element {
  constructor(){this.children=[];this.dataset={};this.value='';this.disabled=false;this.hidden=false;this.textContent='';this.handlers={};this.elements={};this.classList={toggle(){}}}
  addEventListener(type,fn){this.handlers[type]=fn}
  append(...items){this.children.push(...items)} prepend(x){this.children.unshift(x)} insertBefore(x){this.children.push(x)} replaceChildren(...items){this.children=items}
  setAttribute(){} removeAttribute(){} focus(){} click(){}
}
function documentMock(){const nodes=new Map();return {nodes,document:{getElementById(id){if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)},createElement(){return new Element()},querySelectorAll(){return []},body:{setAttribute(){},removeAttribute(){}}}};}
const tick=()=>new Promise(resolve=>setImmediate(resolve));

async function testVoiceEndRetry(){
  const {document,nodes}=documentMock(),calls=[],timeouts=[];let attempts=0;
  const fetch=async(url,options)=>{if(url.endsWith('/end')){calls.push({url,body:JSON.parse(options.body),signal:options.signal});attempts++;if(attempts===1)return {ok:false,status:503,json:async()=>({detail:'temporarily unavailable'})};return {ok:true,json:async()=>({status:'unable_to_assess',voice_cleanup:'requested'})}}return {ok:true,json:async()=>({})}};
  const ctx={document,fetch,window:{addEventListener(){}},navigator:{},AbortController,AbortSignal:{timeout(ms){timeouts.push(ms);return {timeout:ms}}},Blob,setTimeout,clearTimeout,console,performance:{now:()=>1}};
  const code=fs.readFileSync('voice/demo.html','utf8').split('<script>')[1].split('</script>')[0];
  vm.runInNewContext(code+'\nglobalThis.finishTest=finish;globalThis.setActive=s=>active=s;',ctx);
  const s={id:'s',ready:true,stopping:false,abort:new AbortController(),posts:Promise.resolve(),incomplete:false,pendingInputs:new Set(),earlyTranscripts:new Map(),responseText:new Map(),pendingTurns:[],responseTurns:new Map()};
  ctx.setActive(s);await ctx.finishTest(s,'End');
  assert.equal(calls[0].signal.timeout,210000);
  assert.equal(nodes.get('retry-end').disabled,false);
  await nodes.get('retry-end').onclick();
  assert.equal(calls.length,2);assert.equal(calls[1].signal.timeout,210000);assert.deepStrictEqual(calls[0].body,calls[1].body);
  assert.equal(nodes.get('retry-end').disabled,true);
}

async function testCoachQuestionRetry(){
  const {document,nodes}=documentMock(),submissions=[];let count=0;
  const fetch=async(url,options)=>{if(url==='/coach/config')return {ok:true,json:async()=>({mock:true,can_start:true})};if(url.endsWith('/text_turn')){submissions.push(JSON.parse(options.body));count++;if(count===1)return {ok:false,json:async()=>({detail:'provider unavailable'})};return {ok:true,json:async()=>({patient_text:'Yes.'})}}return {ok:true,json:async()=>({})}};
  let uuid=0;const ctx={document,fetch,location:{search:''},URLSearchParams,AbortController,setTimeout,clearTimeout,console,crypto:{randomUUID:()=>`event-${++uuid}`}};
  const code=fs.readFileSync('web/coach.js','utf8');
  vm.runInNewContext(code+'\nglobalThis.setSession=id=>{state.sessionId=id;};',ctx);
  await tick();ctx.setSession('s');nodes.get('question').value='Do you smoke?';
  const submit=()=>nodes.get('turn-form').handlers.submit({preventDefault(){}});
  submit();await tick();submit();await tick();
  assert.equal(submissions.length,2);assert.equal(submissions[0].event_id,submissions[1].event_id);
  nodes.get('question').value='Do you smoke?';submit();await tick();
  assert.notEqual(submissions[1].event_id,submissions[2].event_id);
}
(async()=>{await testVoiceEndRetry();await testCoachQuestionRetry();console.log('PASS: assessment end timeout/retry and stable coaching question IDs')})().catch(e=>{console.error(e);process.exitCode=1});
