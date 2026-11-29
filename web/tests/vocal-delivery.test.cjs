const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.resolve(__dirname, '../../voice/demo.html'), 'utf8').split('<script>')[1].split('</script>')[0];

for (const outcome of ['warm', 'dismissive', 'provider error', 'timeout']) {
  test(`spoken delivery ${outcome} stays separate from patient replies and recovery data`, async () => {
    const nodes = new Map(), sent = [], posted = [], outbox = [], timers = new Map();
    let nextTimer = 0;
    const element = () => ({ children: [], dataset: {}, insertBefore(child) { this.children.push(child); },
      prepend(child) { this.children.unshift(child); } });
    const context = {
      document: { getElementById(id) {
        if (!nodes.has(id)) nodes.set(id, element());
        return nodes.get(id);
      }, createElement: element },
      window: { addEventListener() {} },
      AbortSignal, console: { log() {} },
      setTimeout(callback) { timers.set(++nextTimer, callback); return nextTimer; },
      clearTimeout(id) { timers.delete(id); },
      localStorage: { getItem() { return null; }, setItem(key, value) { outbox.push(JSON.parse(value)); } },
      fetch: async (url, options) => {
        if (options?.body) posted.push(JSON.parse(options.body));
        return { ok: true, json: async () => ({ comfort: 4 }) };
      },
    };
    vm.runInNewContext(source + '\nglobalThis.emit = onEvent;', context);
    const session = { id: 'delivery-test', vocalDelivery: true, nextTurn: 0,
      posts: Promise.resolve(), pendingTurns: [], pendingInputs: new Set(), earlyTranscripts: new Map(),
      inputItems: new Map(), responseText: new Map(), responseTurns: new Map(),
      dc: { readyState: 'open', send: event => sent.push(JSON.parse(event)) } };
    const emit = event => context.emit(session, { data: JSON.stringify(event) });
    emit({ type: 'input_audio_buffer.committed', item_id: 'speech' });
    emit({ type: 'conversation.item.input_audio_transcription.completed', item_id: 'speech', transcript: 'I see.' });
    assert.equal(sent.length, 1);
    const check = sent[0];
    assert.equal(check.response.conversation, 'none');
    assert.deepEqual(check.response.output_modalities, ['text']);
    assert.deepEqual(check.response.input, [{ type: 'item_reference', id: 'speech' }]);

    const metadata = check.response.metadata;
    const done = { type: 'response.done', response: { id: 'delivery', metadata, status: 'completed',
      output: [{ content: [{ type: 'output_text', text: outcome }] }] } };
    emit({ type: 'response.created', response: { id: 'delivery', metadata } });
    emit({ type: 'response.created', response: { id: 'patient' } });
    assert.deepEqual([...session.responseTurns], [['patient', 1]]);
    if (outcome === 'provider error') emit({ type: 'error', error: { event_id: check.event_id } });
    else if (outcome === 'timeout') [...timers.values()][0]();
    else emit(done);
    await session.posts;
    if (outcome === 'timeout' || outcome === 'provider error') emit(done);

    assert.equal(posted.length, 1);
    assert.equal(posted[0].text, 'I see.');
    assert.equal(posted[0].vocal_delivery, ['warm', 'dismissive'].includes(outcome) ? outcome : undefined);
    assert.equal(JSON.stringify(outbox).includes('vocal_delivery'), false);
    assert.equal(session.incomplete, undefined);
    assert.equal(sent.length, 1, 'Only the separate delivery check should be requested from the browser');
  });
}
