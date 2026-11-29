// Protocol regressions only: no microphone, network, model, or clinical scoring.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const script = fs.readFileSync(path.resolve(__dirname, '../../voice/demo.html'), 'utf8').split('<script>')[1].split('</script>')[0];

function client() {
  class Element {
    constructor() { this.children = []; this.dataset = {}; this.textContent = ''; this.value = ''; this.hidden = true; }
    append(node) { node.parent = this; this.children.push(node); }
    prepend(node) { node.parent = this; this.children.unshift(node); }
    insertBefore(node, next) { node.parent = this; const index = this.children.indexOf(next); index < 0 ? this.children.push(node) : this.children.splice(index, 0, node); }
    remove() { if (this.parent) this.parent.children = this.parent.children.filter(node => node !== this); }
    replaceChildren() { this.children = []; }
    addEventListener() {}
  }
  const nodes = new Map(), writes = [], storage = new Map(), sent = [];
  const element = id => { if (!nodes.has(id)) nodes.set(id, new Element()); return nodes.get(id); };
  const context = {
    document: { getElementById: element, createElement: () => new Element(), body: { dataset: {} } },
    window: { addEventListener() {} }, navigator: {}, console, performance: { now: () => 0 },
    setTimeout, clearTimeout, AbortController, AbortSignal, Blob,
    localStorage: { getItem: key => storage.get(key) || null, setItem: (key, value) => storage.set(key, value),
      removeItem: key => storage.delete(key), key: index => [...storage.keys()][index], get length() { return storage.size; } },
    fetch: async (url, options) => {
      assert.equal(/\/voice\/(?:realtime|caption-secret)/.test(url), false, 'No live voice setup');
      const body = options?.body ? JSON.parse(options.body) : null;
      if (body) writes.push({ url, body });
      return { ok: true, json: async () => ({ stub: true, transcript_complete: body?.transcript_complete, voice_cleanup: 'not_applicable' }) };
    },
  };
  vm.runInNewContext(script + '\nglobalThis.eventForTest=onEvent;globalThis.finishForTest=finish;globalThis.activateForTest=s=>{active=s};', context);
  const state = { id: 'offline-transcription', ready: true, stopping: false, posts: Promise.resolve(), incomplete: false,
    nextTurn: 0, currentTurn: 0, pendingTurns: [], inputItems: new Map(), earlyTranscripts: new Map(), pendingInputs: new Set(),
    responseTurns: new Map(), responseText: new Map(), speechStoppedAt: null, abort: new AbortController(),
    dc: { readyState: 'open', send: text => sent.push(JSON.parse(text)), close() { this.readyState = 'closed'; } } };
  return { state, writes, element, context, storage, sent,
    emit: event => context.eventForTest(state, { data: JSON.stringify(event) }),
    commit(id) { this.emit({ type: 'input_audio_buffer.committed', item_id: id }); },
    complete(id, text) { this.emit({ type: 'conversation.item.input_audio_transcription.completed', item_id: id, transcript: text }); },
    delta(id, text) { this.emit({ type: 'conversation.item.input_audio_transcription.delta', item_id: id, delta: text }); },
  };
}

for (const text of ['', ' \n\t ']) {
  test(`empty completion ${JSON.stringify(text)} clears pending state and saves no invented speech`, async () => {
    const api = client(); api.commit('empty'); api.complete('empty', text); await api.state.posts;
    assert.equal(api.state.pendingInputs.size, 0);
    assert.equal(api.state.incomplete, true);
    assert.equal(api.writes.length, 0);
    assert.equal(api.element('transcription-notice').hidden, false);
    assert.match(api.element('transcription-notice').textContent, /repeat or type/);
    assert.equal(api.element('log').children.some(node => node.className === 'error'), false);
  });
}

test('completion before commit does not reintroduce a permanently pending empty input', async () => {
  const api = client(); api.complete('early', ''); api.commit('early');
  assert.equal(api.state.pendingInputs.size, 0);
  api.complete('early', 'Recognized later.'); await api.state.posts;
  assert.equal(api.writes.length, 1);
  assert.equal(api.writes[0].body.turn_idx, 1);
  assert.equal(api.writes[0].body.text, 'Recognized later.');
  assert.equal(api.element('transcription-notice').hidden, true);
  assert.equal(api.state.incomplete, true, 'Historical capture limits are not silently cleared');
});

test('main-channel deltas are preserved verbatim as partial speech when completion is empty', async () => {
  const api = client(); api.commit('partial'); api.delta('partial', 'Actual '); api.delta('partial', 'received words ');
  await api.state.posts; assert.equal(api.writes.length, 0, 'Provisional speech is not saved as final');
  api.complete('partial', ''); await api.state.posts;
  assert.equal(api.writes.length, 1);
  assert.equal(api.writes[0].body.text, 'Actual received words ');
  assert.equal(api.writes[0].body.delivery_status, 'unverified');
  assert.equal(api.writes[0].body.event_id, 'input:partial');
  assert.equal(api.writes[0].body.association_status, 'matched');
  assert.match(api.element('conversation').children[0].textContent, /^Student \(partial transcript\):/);
});

test('a later final completion upgrades one displayed utterance using the same recording identity', async () => {
  const api = client(); api.commit('upgrade'); api.delta('upgrade', 'Actual '); api.complete('upgrade', ''); await api.state.posts;
  api.complete('upgrade', 'Actual final words.'); await api.state.posts;
  assert.equal(api.writes.length, 2);
  assert.equal(api.writes[0].body.event_id, api.writes[1].body.event_id);
  assert.equal(api.writes[1].body.delivery_status, 'final');
  assert.equal(api.element('conversation').children.length, 1);
  assert.equal(api.element('conversation').children[0].textContent, 'Student: Actual final words.');
  assert.equal(api.element('transcription-notice').hidden, true);
});

test('failed completion preserves received deltas and closes only the affected pending item', async () => {
  const api = client(); api.commit('failed'); api.commit('other'); api.delta('failed', 'Received fragment');
  api.emit({ type: 'conversation.item.input_audio_transcription.failed', item_id: 'failed' }); await api.state.posts;
  assert.equal(api.state.pendingInputs.has('failed'), false);
  assert.equal(api.state.pendingInputs.has('other'), true);
  assert.equal(api.writes[0].body.text, 'Received fragment');
  assert.equal(api.writes[0].body.delivery_status, 'unverified');
});

test('missing item ID preserves real words as unmatched and never guesses the current turn', async () => {
  const api = client(); api.commit('known'); api.complete(undefined, 'Words without an association.'); await api.state.posts;
  assert.equal(api.writes.length, 1);
  assert.match(api.writes[0].url, /\/transcript_fragment$/);
  assert.equal(api.writes[0].body.turn_idx, null);
  assert.equal(api.writes[0].body.association_status, 'unmatched');
  assert.equal(api.writes[0].body.text, 'Words without an association.');
  assert.equal(api.state.pendingInputs.has('known'), true);
});

test('duplicate empty or failed completions cannot downgrade a final transcript', async () => {
  const api = client(); api.commit('final'); api.complete('final', 'Final words.'); await api.state.posts;
  api.complete('final', ''); api.complete('final', 'Final words.');
  api.emit({ type: 'conversation.item.input_audio_transcription.failed', item_id: 'final' }); await api.state.posts;
  assert.equal(api.writes.length, 1);
  assert.equal(api.state.incomplete, false);
  assert.equal(api.element('transcription-notice').hidden, true);
});

test('partial completion before turn association retains its uncertainty after commit', async () => {
  const api = client(); api.delta('early-partial', 'Actual early fragment'); api.complete('early-partial', '');
  assert.equal(api.writes.length, 0);
  api.commit('early-partial'); await api.state.posts;
  assert.equal(api.writes[0].body.text, 'Actual early fragment');
  assert.equal(api.writes[0].body.delivery_status, 'unverified');
  assert.equal(api.writes[0].body.turn_idx, 1);
  assert.equal(api.state.pendingInputs.size, 0);
});

test('independent live captions are never substituted for missing primary transcript text', async () => {
  const api = client(); api.commit('empty');
  api.state.captionItem = 'empty'; api.state.captionText = 'Independent provisional words';
  api.complete('empty', ''); await api.state.posts;
  assert.equal(api.writes.length, 0);
  assert.equal(api.state.captionItem, null);
  assert.equal(api.state.captionText, '');
});

test('the next successful utterance clears the active prompt while retaining the gap in metadata and history', async () => {
  const api = client(); api.commit('empty'); api.complete('empty', '');
  api.commit('next'); api.complete('next', 'Successfully recognized.'); await api.state.posts;
  assert.equal(api.state.pendingInputs.size, 0);
  assert.equal(api.element('transcription-notice').hidden, true);
  assert.equal(api.state.incomplete, true);
  assert.equal(api.element('log').children.filter(node => node.dataset.kind === 'transcription-warning').length, 1);
});

test('typing clears the repeat prompt without erasing recording limitations', async () => {
  const api = client(); api.context.activateForTest(api.state);
  api.commit('empty'); api.complete('empty', ''); api.element('message').value = 'Typed protocol question.';
  api.element('form').onsubmit({ preventDefault() {} }); await api.state.posts;
  assert.equal(api.writes[0].body.source, 'typed');
  assert.equal(api.writes[0].body.text, 'Typed protocol question.');
  assert.equal(api.element('transcription-notice').hidden, true);
  assert.equal(api.state.incomplete, true);
});

test('ending after an empty utterance still reports incomplete capture despite the cleared pending queue', async () => {
  const api = client(); api.commit('empty'); api.complete('empty', '');
  api.emit({ type: 'response.created', response: { id: 'reply' } });
  api.emit({ type: 'response.output_audio_transcript.done', response_id: 'reply', transcript: 'Okay.' });
  api.emit({ type: 'response.done', response: { id: 'reply', status: 'completed' } }); await api.state.posts;
  api.state.dc.readyState = 'closed';
  await api.context.finishForTest(api.state);
  assert.equal(api.state.pendingInputs.size, 0);
  assert.equal(api.writes.find(write => write.url.endsWith('/end')).body.transcript_complete, false);
  assert.equal(api.writes.some(write => write.body.text === ''), false);
});

test('deltas remain recoverable if the final event never arrives before the session ends', async () => {
  const api = client(); api.commit('unfinished'); api.delta('unfinished', 'Saved before completion');
  const drafts = [...api.storage.values()].map(value => JSON.parse(value));
  assert.ok(drafts.some(draft => draft.body?.text === 'Saved before completion' && draft.body.delivery_status === 'unverified'));
  api.state.dc.readyState = 'closed';
  await api.context.finishForTest(api.state);
  const partial = api.writes.find(write => write.body.event_id === 'input:unfinished');
  assert.equal(partial.body.text, 'Saved before completion');
  assert.equal(partial.body.delivery_status, 'unverified');
  assert.equal(api.writes.find(write => write.url.endsWith('/end')).body.transcript_complete, false);
});

test('a duplicate empty completion does not reopen a dismissed warning or replace a partial-text warning', async () => {
  const api = client(); api.commit('empty'); api.complete('empty', '');
  api.element('transcription-notice').hidden = true;
  api.complete('empty', '');
  assert.equal(api.element('transcription-notice').hidden, true);
  assert.equal(api.element('log').children.filter(node => node.dataset.kind === 'transcription-warning').length, 1);
  api.commit('partial'); api.delta('partial', 'Received words'); api.complete('partial', ''); await api.state.posts;
  const message = api.element('transcription-notice').textContent;
  api.complete('partial', ''); await api.state.posts;
  assert.equal(api.element('transcription-notice').textContent, message);
  assert.equal(api.writes.length, 1);
});

test('an unfinished fragment without a commit stays both partial and unmatched when the session ends', async () => {
  const api = client(); api.delta('without-commit', 'Unassociated received words');
  api.state.dc.readyState = 'closed';
  await api.context.finishForTest(api.state);
  const fragment = api.writes.find(write => write.url.endsWith('/transcript_fragment'));
  assert.equal(fragment.body.text, 'Unassociated received words');
  assert.equal(fragment.body.delivery_status, 'unverified');
  assert.equal(fragment.body.association_status, 'unmatched');
  assert.equal(fragment.body.turn_idx, null);
  assert.match(api.element('conversation').children[0].textContent, /^Student \(partial transcript, unmatched\):/);
});
