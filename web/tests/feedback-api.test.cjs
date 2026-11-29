const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('../node_modules/typescript');

// Exercise the real client adapter with a controlled transport; no network or model calls.
function client(reply) {
  const calls = [];
  const module = { exports: {} };
  const source = fs.readFileSync(path.join(__dirname, '../src/api/feedback.ts'), 'utf8');
  const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  vm.runInNewContext(js, {
    module, exports: module.exports,
    AbortSignal: { timeout: milliseconds => ({ milliseconds }) },
    fetch: async (url, options) => { calls.push({ url, options }); return reply; },
  });
  return { ...module.exports, calls };
}

function view(id = 'saved-id') {
  return { session_id: id, patient: { name: 'Offline UI contract', age: null },
    status: 'needs_review', mock: false, reason_codes: [], transcript: [], criteria: [],
    rubric: {}, sources: {}, grading: { sections: [], percentage: null },
    assessment_context: { profile: 'general', case_context_included: false, persona_context_included: false },
  };
}

test('feedback reads the authenticated saved session and never starts an assessment', async () => {
  const data = view('saved/id');
  const api = client({ ok: true, json: async () => data });
  assert.equal(await api.loadFeedback('saved/id', 'student-token'), data);
  assert.equal(api.calls.length, 1);
  assert.equal(api.calls[0].url, '/api/sessions/saved%2Fid/debrief');
  assert.equal(api.calls[0].options.method, 'GET');
  assert.equal(api.calls[0].options.headers['X-Medlearn-Token'], 'student-token');
  assert.equal(api.calls[0].options.signal.milliseconds, 15000);
});

test('submission sends the saved form once and waits for all three five-minute stage deadlines', async () => {
  const report = { status: 'needs_review' };
  const body = { diagnosis: 'Offline form', reflection: { went_well: 'Listened' }, transcript_complete: true };
  const api = client({ ok: true, json: async () => report });
  assert.equal(await api.submitAssessment('saved-id', body, 'student-token'), report);
  assert.equal(api.calls.length, 1);
  assert.equal(api.calls[0].url, '/api/sessions/saved-id/end');
  assert.equal(api.calls[0].options.method, 'POST');
  assert.equal(api.calls[0].options.body, JSON.stringify(body));
  assert.equal(api.calls[0].options.signal.milliseconds, 915000);
});

test('authorization and processing failures are surfaced without retrying or substituting grades', async () => {
  for (const status of [403, 409, 503]) {
    const api = client({ ok: false, status, json: async () => ({ detail: 'Saved assessment unavailable' }) });
    await assert.rejects(api.loadFeedback('saved-id', ''), /Saved assessment unavailable/);
    assert.equal(api.calls.length, 1);
  }
});

test('mismatched or incomplete responses cannot be displayed as this student assessment', async () => {
  for (const data of [view('other-session'), { ...view(), rubric: null }, { ...view(), assessment_context: null }]) {
    const api = client({ ok: true, json: async () => data });
    await assert.rejects(api.loadFeedback('saved-id', ''), /could not be read/);
  }
});

test('unreadable server output produces a readable error instead of a fabricated result', async () => {
  const api = client({ ok: false, json: async () => { throw Error('not JSON'); } });
  await assert.rejects(api.loadFeedback('saved-id', ''), /unreadable response/);
});

test('the display adapter preserves zero scores, exact evidence and authoritative backend grading', () => {
  const source = view();
  const evidence = [{ turn_id: 42, quote: 'Offline protocol question' }];
  source.criteria = [{ id: 'clinical_timing', status: 'rated', score: 0, rationale: 'Offline contract check', evidence,
    strengths: [], actions: [{ criterion: 'clinical_timing', text: 'Offline action', evidence }] }];
  source.grading = { percentage: 0, criterion_percentages: { clinical_timing: 0 }, sections: [] };
  source.excluded_turn_ids = [];
  const api = client({});
  const report = api.assessmentReport(source);
  assert.equal(report.criteria.clinical_timing.score, 0);
  assert.equal(report.criteria.clinical_timing.evidence, evidence);
  assert.equal(report.grading, source.grading);
  assert.equal(report.grading.percentage, 0);
  assert.equal(report.actions.length, 1);
});
