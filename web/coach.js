'use strict';

const byId = (id) => document.getElementById(id);
// Behind the /api prefix (Vercel, Vite proxy) the backend routes live under /api.
const apiPath = (path) => (location.pathname.startsWith('/api/') ? '/api' : '') + path;
const state = { sessionId: null, view: null, criterion: null, target: null, before: null,
  live: false, busy: false, config: null, pendingTurn: null };

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function notice(message = '') {
  byId('notice').textContent = message;
  byId('notice').hidden = !message;
}

async function api(path, body) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), body && path.endsWith('/end') ? 915000 : 210000);
  try {
    const response = await fetch(apiPath(path), {
      method: body === undefined ? 'GET' : 'POST', signal: controller.signal,
      headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
        'X-Medlearn-Token': byId('access-token').value },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The request could not be completed.');
    return data;
  } finally { clearTimeout(timeout); }
}

async function perform(operation) {
  if (state.busy) return;
  state.busy = true;
  const buttons = [...document.querySelectorAll('button')];
  const disabled = buttons.map((button) => button.disabled);
  buttons.forEach((button) => { button.disabled = true; });
  document.body.setAttribute('aria-busy', 'true');
  notice();
  try { await operation(); }
  catch (error) {
    notice(error.name === 'AbortError' ? 'The request timed out. You can retry using this session ID.' : error.message);
  } finally {
    state.busy = false;
    buttons.forEach((button, i) => { button.disabled = disabled[i]; });
    document.body.removeAttribute('aria-busy');
    byId('start-button').disabled = !state.config?.can_start;
    byId('retry-button').disabled = !state.config?.can_retry;
  }
}

function stage(name) {
  document.querySelectorAll('.steps span').forEach((item) => item.removeAttribute('aria-current'));
  byId(`step-${name}`).setAttribute('aria-current', 'step');
}

function transcript(turns) {
  byId('transcript').replaceChildren();
  for (const turn of turns) {
    const item = node('li');
    item.dataset.turn = String(turn.id);
    item.append(node('small', `${turn.role === 'student' ? 'You' : 'Patient'} · Turn ${turn.id}`), node('p', turn.text));
    byId('transcript').append(item);
  }
}

function highlight(ids) {
  const selected = new Set(ids.map(String));
  document.querySelectorAll('#transcript li').forEach((item) => {
    item.classList.toggle('highlight', selected.has(item.dataset.turn));
  });
}

function citation(ref, container) {
  const button = node('button', `“${ref.quote}”`, 'citation');
  button.type = 'button';
  button.append(node('small', `Show turn ${ref.turn_id}`));
  button.addEventListener('click', () => {
    highlight([ref.turn_id]);
    const turn = [...byId('transcript').children].find((item) => item.dataset.turn === String(ref.turn_id));
    turn?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    if (state.view?.transcript.some((item) => item.id === ref.turn_id && item.role === 'student')) {
      state.target = ref.turn_id;
      updateRetry();
    }
  });
  container.append(button);
}

function selectedCard() { return state.view?.criteria.find((card) => card.id === state.criterion); }

function updateRetry() {
  const card = selectedCard();
  const ready = card?.score !== null && card?.score !== undefined && state.target !== null;
  byId('retry-button').hidden = !ready;
  byId('retry-button').disabled = !state.config?.can_retry;
  byId('retry-explanation').textContent = ready
    ? state.config?.retry_reason || 'Return to this question with the same patient and earlier conversation.'
    : 'Select a cited student question from a reliably assessed criterion to practise that moment.';
}

function criterion() {
  const card = selectedCard();
  const detail = byId('criterion-detail');
  detail.replaceChildren();
  if (!card) { updateRetry(); return; }
  state.target = card.question_turn_id ?? null;
  highlight(card.evidence.map((ref) => ref.turn_id));
  detail.append(node('h3', 'What this criterion looks for'), node('p', card.observable));
  const observation = node('div', undefined, 'observation');
  const percentage = state.view?.grading?.criterion_percentages[card.id];
  observation.append(node('strong', percentage == null ? 'Grade unavailable' : `${percentage}% · ${card.anchor}`),
    node('p', card.rationale));
  detail.append(observation);
  for (const ref of card.evidence) citation(ref, detail);
  for (const flag of card.flags) detail.append(node('p', flag.reason.replaceAll('_', ' '), 'integrity'));
  if (card.actions.length) detail.append(node('h3', 'Try next time'));
  for (const action of card.actions) detail.append(node('p', action.text));
  if (card.strengths.length) detail.append(node('h3', 'Keep doing'));
  for (const strength of card.strengths) detail.append(node('p', strength.text));
  if (card.sources.length) detail.append(node('h3', 'Rubric sources'));
  for (const source of card.sources) {
    const label = `${source.source_id.replaceAll('_', ' ')} · ${source.locator}`;
    let element = node('p', label, 'source');
    try {
      const url = new URL(source.url);
      if (url.protocol === 'https:') {
        element = node('a', label, 'source');
        element.href = url.href; element.target = '_blank'; element.rel = 'noopener noreferrer';
      }
    } catch { /* Legacy source records carry their locator without a URL. */ }
    detail.append(element);
  }
  updateRetry();
  updateSectionSelection();
}

function updateSectionSelection() {
  const sections = state.view?.grading?.sections || [];
  const selected = sections.find(section => section.criterion_ids.includes(state.criterion));
  for (const button of byId('section-grades').children) {
    button.setAttribute('aria-pressed', String(button.dataset.section === selected?.id));
  }
  byId('section-grade-reason').textContent = selected?.reason || '';
}

function sectionGrades(grading) {
  byId('section-grades').replaceChildren();
  byId('final-grade').replaceChildren();
  if (!grading) return;
  for (const section of grading.sections) {
    const button = node('button', undefined, 'section-grade');
    button.type = 'button'; button.dataset.section = section.id;
    button.append(node('small', `${section.weight}% of final grade`), node('span', section.title),
      node('strong', section.percentage === null ? section.status === 'not_applicable' ? 'Not applicable' : 'Unavailable' : `${section.percentage}%`));
    button.addEventListener('click', () => {
      if (section.criterion_ids.length) {
        state.criterion = section.criterion_ids[0];
        byId('criterion').value = state.criterion;
        criterion();
      }
      byId('section-grade-reason').textContent = section.reason;
    });
    byId('section-grades').append(button);
  }
  byId('final-grade').append(node('h3', 'Final overall grade'),
    node('strong', grading.percentage === null ? 'Grade unavailable' : `${grading.percentage}%`),
    node('p', grading.formula), node('p', grading.reason));
}

async function loadReview(sessionId) {
  const view = await api(`/sessions/${encodeURIComponent(sessionId)}/debrief`);
  state.view = view;
  state.sessionId = sessionId;
  state.live = false;
  state.criterion = view.criteria.find((card) => card.actions.length)?.id ?? view.criteria[0]?.id;
  byId('start-form').hidden = true;
  byId('turn-form').hidden = true;
  byId('reflection').hidden = false;
  byId('reflection-text').value = view.reflection.next_question || '';
  byId('review-empty').hidden = true;
  byId('review-content').hidden = false;
  byId('comparison').hidden = true;
  byId('session-label').textContent = sessionId;
  byId('conversation-title').textContent = 'Your conversation';
  byId('review-title').textContent = 'Review your approach';
  byId('assessment-status').textContent = view.status.replaceAll('_', ' ');
  byId('criterion').replaceChildren(...view.criteria.map((card) => {
    const option = node('option', card.title); option.value = card.id; return option;
  }));
  byId('criterion').value = state.criterion || '';
  byId('criterion').hidden = !view.criteria.length;
  byId('integrity').hidden = !view.reason_codes.length && !view.mock;
  byId('integrity').textContent = view.mock
    ? 'This session used mock mode. It has no measured assessment scores.'
    : view.reason_codes.map((reason) => reason.replaceAll('_', ' ')).join(' · ');
  transcript(view.transcript);
  sectionGrades(view.grading);
  criterion();
  stage('review');
}

function liveSession(session, turns = []) {
  state.sessionId = session.session_id;
  state.pendingTurn = null;
  state.live = true;
  state.view = null;
  byId('session-label').textContent = session.session_id;
  byId('start-form').hidden = true;
  byId('turn-form').hidden = false;
  byId('review-content').hidden = true;
  byId('review-empty').hidden = false;
  byId('comparison').hidden = true;
  byId('reflection').hidden = true;
  byId('conversation-title').textContent = state.before ? 'Try a different approach' : 'Your conversation';
  transcript(turns);
  stage(state.before ? 'retry' : 'interview');
  byId('question').focus();
}

byId('load-form').addEventListener('submit', (event) => {
  event.preventDefault();
  perform(async () => { await loadReview(byId('session-id').value.trim()); state.before = null; });
});

byId('criterion').addEventListener('change', () => { state.criterion = byId('criterion').value; criterion(); });

byId('reflection').addEventListener('submit', (event) => {
  event.preventDefault();
  perform(async () => {
    await api(`/sessions/${encodeURIComponent(state.sessionId)}/reflection`, {
      reflection: { next_question: byId('reflection-text').value.trim() },
    });
    notice('Reflection saved.');
  });
});

byId('start-form').addEventListener('submit', (event) => {
  event.preventDefault();
  perform(async () => {
    const body = Object.fromEntries(new FormData(event.target));
    state.before = null;
    liveSession(await api('/sessions', { ...body, mode: 'text' }));
  });
});

byId('turn-form').addEventListener('submit', (event) => {
  event.preventDefault();
  perform(async () => {
    const text = byId('question').value.trim();
    if (!text) return;
    if (!state.pendingTurn || state.pendingTurn.text !== text || state.pendingTurn.sessionId !== state.sessionId) {
      state.pendingTurn = { text, sessionId: state.sessionId,
        eventId: globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}` };
    }
    const pending = state.pendingTurn;
    const answer = await api(`/sessions/${encodeURIComponent(state.sessionId)}/text_turn`, { text, event_id: pending.eventId });
    const count = byId('transcript').children.length;
    for (const [index, role, words] of [[count + 1, 'You', text], [count + 2, 'Patient', answer.patient_text]]) {
      const turn = node('li');
      turn.append(node('small', `${role} · Turn ${index}`), node('p', words));
      byId('transcript').append(turn);
    }
    if (state.pendingTurn === pending) state.pendingTurn = null;
    if (byId('question').value.trim() === text) byId('question').value = '';
    byId('question').focus();
  });
});

byId('question').addEventListener('input', () => {
  if (state.pendingTurn && byId('question').value.trim() !== state.pendingTurn.text) state.pendingTurn = null;
});


function showComparison(result) {
  const detail = byId('comparison-detail');
  detail.replaceChildren();
  byId('comparison').hidden = false;
  if (result.status === 'compared') {
    const labels = { higher_anchor: 'A higher anchor in this attempt', same_anchor: 'The same anchor in this attempt', lower_anchor: 'A lower anchor in this attempt' };
    byId('comparison-title').textContent = labels[result.direction];
    for (const [key, label] of [['before', 'Earlier attempt'], ['after', 'Later attempt']]) {
      const card = result[key];
      const item = node('div', undefined, 'compare-card');
      item.append(node('strong', `${label} · ${card.score * 50}%`), node('p', card.anchor), node('p', card.rationale));
      for (const ref of card.evidence) item.append(node('blockquote', `“${ref.quote}”`));
      detail.append(item);
    }
    detail.append(node('p', result.scope, 'muted'));
  } else {
    byId('comparison-title').textContent = 'Comparison unavailable';
    detail.append(node('p', result.reason_codes.map((code) => code.replaceAll('_', ' ')).join(' · ')));
}
stage('compare');
}

byId('end-button').addEventListener('click', () => perform(async () => {
  notice('Assessing the completed interview. Checking evidence and reviewing feedback…');
  await api(`/sessions/${encodeURIComponent(state.sessionId)}/end`, { reflection: {} });
  await loadReview(state.sessionId);
  if (state.before) {
    const result = await api(`/sessions/${encodeURIComponent(state.before.sessionId)}/compare/${encodeURIComponent(state.sessionId)}?criterion_id=${encodeURIComponent(state.before.criterion)}`);
    showComparison(result);
  }
  notice();
}));

byId('retry-button').addEventListener('click', () => perform(async () => {
  const earlier = state.sessionId;
  const selected = state.criterion;
  const retry = await api(`/sessions/${encodeURIComponent(earlier)}/retry`, {
    criterion_id: selected, turn_id: state.target,
    reflection: byId('reflection-text').value.trim(), request_id: crypto.randomUUID(),
  });
  state.before = { sessionId: earlier, criterion: selected };
  liveSession(retry, retry.transcript);
  notice(`Practice focus · ${retry.objective}`);
}));

perform(async () => {
  state.config = await api('/coach/config');
  byId('connection').textContent = state.config.mock ? 'Mock mode' : 'Local practice';
  byId('availability').textContent = state.config.start_reason || '';
  if (state.config.case_id) byId('start-form').elements.case_id.value = state.config.case_id;
  if (state.config.persona_id) byId('start-form').elements.persona_id.value = state.config.persona_id;
  const sessionId = new URLSearchParams(location.search).get('session');
  if (sessionId) { byId('session-id').value = sessionId; await loadReview(sessionId); }
});

byId('compare-form').addEventListener('submit', (event) => {
  event.preventDefault();
  perform(async () => {
    const other = byId('comparison-session').value.trim();
    const result = await api(
      '/sessions/' + encodeURIComponent(state.sessionId) + '/compare/' + encodeURIComponent(other)
      + '?criterion_id=' + encodeURIComponent(state.criterion)
    );
    showComparison(result);
  });
});
