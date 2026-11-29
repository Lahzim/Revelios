const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const script = fs.readFileSync(path.resolve(__dirname, '../../voice/demo.html'), 'utf8').split('<script>')[1].split('</script>')[0];

test('a saved comfort update directs the reply and departure drains audio before assessment handoff', async () => {
  const writes = [], sent = [], handoffs = [], nodes = new Map();
  let acknowledge;
  const waiting = new Promise(resolve => { acknowledge = resolve; });
  class Element {
    constructor() { this.children = []; this.dataset = {}; }
    prepend(node) { this.children.unshift(node); }
    insertBefore(node) { this.children.push(node); }
  }
  const node = id => {
    if (!nodes.has(id)) nodes.set(id, new Element());
    return nodes.get(id);
  };
  const context = {
    document: { getElementById: node, createElement: () => new Element(), dispatchEvent: event => handoffs.push(event) },
    window: { addEventListener() {} },
    CustomEvent: class { constructor(type, { detail }) { this.type = type; this.detail = detail; } },
    setTimeout, clearTimeout, AbortController, AbortSignal,
    fetch: async (url, options) => {
      if (options?.body) writes.push({ url, body: JSON.parse(options.body) });
      return { ok: true, json: async () => url.endsWith('/turn') ? waiting : { voice_cleanup: 'requested' } };
    },
  };
  vm.runInNewContext(script + '\nglobalThis.emit = onEvent;', context);
  const track = { enabled: true, stop() {} };
  const session = { id: 'voice-comfort', assessmentFlow: true, ready: true, manualResponse: true,
    posts: Promise.resolve(), abort: new AbortController(), inputItems: new Map(), pendingInputs: new Set(),
    earlyTranscripts: new Map(), nextTurn: 0, pendingTurns: [], responseTurns: new Map(), responseText: new Map(),
    stream: { getTracks: () => [track], getAudioTracks: () => [track] },
    dc: { readyState: 'open', send: wire => sent.push(JSON.parse(wire)), close() { this.readyState = 'closed'; } },
  };
  const emit = event => context.emit(session, { data: JSON.stringify(event) });
  emit({ type: 'input_audio_buffer.committed', item_id: 'speech' });
  emit({ type: 'conversation.item.input_audio_transcription.completed', item_id: 'speech', transcript: "You're wasting my time." });
  assert.equal(sent.length, 0);
  acknowledge({ patient_left: true, delivery_direction: 'Say goodbye in a tearful voice.' });
  await session.posts;
  assert.equal(track.enabled, false);
  assert.equal(node('send').disabled, true);
  assert.deepEqual(sent.map(event => event.type), ['conversation.item.create', 'response.create']);
  assert.equal(sent[0].item.role, 'system');
  assert.equal(sent[0].item.content[0].text, 'Say goodbye in a tearful voice.');

  const id = 'farewell';
  emit({ type: 'response.created', response: { id, metadata: sent[1].response.metadata } });
  emit({ type: 'response.output_audio_transcript.done', response_id: id, transcript: "I'm going to leave now." });
  emit({ type: 'response.done', response: { id, status: 'completed' } });
  assert.equal(session.finishPromise, undefined, 'The farewell is still playing');
  emit({ type: 'output_audio_buffer.stopped', response_id: id });
  await session.finishPromise;

  assert.deepEqual(writes.map(item => item.url), ['/sessions/voice-comfort/turn', '/sessions/voice-comfort/patient_turn', '/voice/stop']);
  assert.equal(writes[1].body.turn_idx, writes[0].body.turn_idx);
  assert.equal(handoffs[0].type, 'medlearn:assessment-ready');
  assert.equal(handoffs[0].detail.patientLeft, true);
});
