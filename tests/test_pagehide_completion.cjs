const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync('voice/demo.html','utf8').split('<script>')[1].split('</script>')[0];
class Element{constructor(){this.children=[];this.dataset={};this.value='';this.disabled=false}prepend(x){this.children.unshift(x)}replaceChildren(){this.children=[]}append(x){this.children.push(x)}insertBefore(x){this.children.push(x)}}
function setup(fetch){const nodes=new Map(),handlers={};const document={getElementById(id){if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)},createElement(){return new Element()}};
 const ctx={document,fetch,window:{addEventListener(k,fn){handlers[k]=fn}},navigator:{},AbortController,AbortSignal:{timeout(ms){return {timeout:ms}}},Blob,setTimeout,clearTimeout,console,performance:{now:()=>0}};
 vm.runInNewContext(code+'\nglobalThis.finishTest=finish;globalThis.setActive=s=>active=s;',ctx);return {ctx,handlers};}
function session(id,posts=Promise.resolve()){return {id,ready:true,stopping:false,abort:new AbortController(),posts,incomplete:false,pendingInputs:new Set(),earlyTranscripts:new Map(),responseText:new Map(),pendingTurns:[],responseTurns:new Map()};}
const ok={ok:true,json:async()=>({status:'unable_to_assess',voice_cleanup:'requested'})},tick=()=>new Promise(r=>setImmediate(r));
(async()=>{
 let resolveEnd;const endWait=new Promise(r=>resolveEnd=r),calls=[];
 const fetch=async(url,opts)=>{if(url.endsWith('/end')){calls.push(JSON.parse(opts.body));return calls.length===1?await endWait:ok}return ok};
 const tab=setup(fetch),s=session('first');tab.ctx.setActive(s);const finishing=tab.ctx.finishTest(s,'End');await tick();
 assert.equal(calls.length,1);assert.equal(calls[0].transcript_complete,null);
 tab.handlers.pagehide();await tick();assert.equal(calls.length,2);assert.deepStrictEqual(calls[1],calls[0]);
 resolveEnd(ok);await finishing;
 let resolvePosts;const posts=new Promise(r=>resolvePosts=r),earlyCalls=[];
 const early=setup(async(url,opts)=>{if(url.endsWith('/end'))earlyCalls.push(JSON.parse(opts.body));return ok});
 const s2=session('second',posts);early.ctx.setActive(s2);const finishing2=early.ctx.finishTest(s2,'End');await tick();
 early.handlers.pagehide();await tick();assert.equal(earlyCalls[0].transcript_complete,false);
 resolvePosts();await finishing2;
 console.log('PASS: pagehide preserves the flushed payload and marks an undrained session incomplete');
})().catch(e=>{console.error(e);process.exitCode=1});
