const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const code=fs.readFileSync(path.join(__dirname,'../voice/demo.html'),'utf8').split('<script>')[1].split('</script>')[0];
class Element {constructor(){this.children=[];this.dataset={};this.value='';this.disabled=false;this.textContent=''}append(x){this.children.push(x)}prepend(x){this.children.unshift(x)}insertBefore(x){this.children.push(x)}replaceChildren(){this.children=[]}}
const elements=new Map(),calls=[],events=[];let failStop=true;
const document={getElementById(id){if(!elements.has(id))elements.set(id,new Element());return elements.get(id)},createElement(){return new Element()},dispatchEvent(event){events.push(event)},body:{dataset:{assessmentFlow:'true'}}};
const fetch=async(url,opts)=>{if(opts?.body)calls.push({url,body:JSON.parse(opts.body)});if(url.endsWith('/voice/stop')&&failStop)return {ok:false,status:503,json:async()=>({detail:'try again'})};return {ok:true,json:async()=>({voice_cleanup:'requested'})}};
class CustomEvent {constructor(type,options){this.type=type;this.detail=options.detail}}
const ctx={document,fetch,CustomEvent,window:{addEventListener(){}},navigator:{},AbortController,AbortSignal,Blob,setTimeout,clearTimeout,console,performance:{now:()=>1}};
vm.runInNewContext(code+'\nglobalThis.finishTest=finish;globalThis.setActive=s=>active=s;',ctx);
(async()=>{
  const s={id:'real-session',assessmentFlow:true,userEnded:true,ready:true,stopping:false,abort:new AbortController(),posts:Promise.resolve(),incomplete:true,pendingInputs:new Set(),earlyTranscripts:new Map(),responseText:new Map(),pendingTurns:[],responseTurns:new Map()};
  ctx.setActive(s);await ctx.finishTest(s,'Ended');
  assert(calls.some(x=>x.url.endsWith('/voice/stop')));
  assert(!calls.some(x=>x.url.endsWith('/end')),'assessment must wait for the student form');
  assert.equal(events.length,0);assert.equal(elements.get('retry-end').disabled,false);
  failStop=false;await elements.get('retry-end').onclick();
  assert.equal(events.length,1);assert.equal(events[0].type,'medlearn:assessment-ready');
  assert.equal(events[0].detail.sessionId,'real-session');assert.equal(events[0].detail.transcriptComplete,false);
  assert(!calls.some(x=>x.url.endsWith('/end')));
  console.log('PASS: voice stop retry hands off incomplete transcript without prematurely submitting assessment');
})().catch(e=>{console.error(e);process.exitCode=1});
