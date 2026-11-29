import './assessment-lab.css';
import { useEffect, useRef, useState } from 'react';
import { request } from './api/assessment';
import type { LabConfig, LabView } from './api/assessment';
import AssessmentGrades from './components/AssessmentGrades';

type Tab = 'sources' | 'rubric' | 'persona' | 'requests';
const profiles = [
  ['chest_discomfort', 'Chest discomfort'], ['general', 'General interview'],
  ['suspected_heart_attack', 'Suspected heart attack exercise'],
];
const pretty = (value: unknown) => JSON.stringify(value, null, 2);
const readable = (value: string) => value.replaceAll('_', ' ');

function JsonDetails({ value, label }: { value: unknown; label: string }) {
  return <details className="json-details"><summary>{label}</summary><pre>{pretty(value)}</pre></details>;
}

export default function AssessmentLab() {
  const [config, setConfig] = useState<LabConfig | null>(null);
  const [input, setInput] = useState('');
  const [profile, setProfile] = useState('chest_discomfort');
  const [view, setView] = useState<LabView | null>(null);
  const [stamp, setStamp] = useState('');
  const [tab, setTab] = useState<Tab>('sources');
  const [busy, setBusy] = useState<'loading' | 'preview' | 'run' | 'settings' | null>('loading');
  const [error, setError] = useState('');
  const [selectedTurn, setSelectedTurn] = useState<number | null>(null);
  const [inputTab, setInputTab] = useState<'json' | 'transcript'>('json');
  const fileInput = useRef<HTMLInputElement>(null);
  const dirty = stamp !== input + profile || !!view?.requires_preview;
  const release = view?.prepared.release;
  const providerFailure = view?.report?.provider_failure || view?.failure_diagnostics;
  const outputLimitReached = providerFailure?.finish_reason === 'length';
  const whitespaceLoop = providerFailure?.finish_reason === 'whitespace_loop';
  const failedValidation = view?.report?.reason_codes.includes('unsupported_assessment') && !outputLimitReached;
  const processingFailure = failedValidation || !!providerFailure || view?.report?.reason_codes.includes('provider_unavailable');
  const reviewRejected = view?.report?.reason_codes.includes('review_flagged');
  const failedStage = view?.report?.validation_failure?.stage || providerFailure?.stage || view?.trace.at(-1)?.stage;
  const providerTimedOut = view?.report?.provider_failure?.type === 'APITimeoutError' || view?.report?.reason_codes.includes('provider_timeout');
  const callLimit = view?.recovery?.prepared ? view.recovery.model_calls_remaining : 3;
  let completeInterview = false;
  let validInput = false;
  try {
    const parsed = JSON.parse(input);
    validInput = parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed);
    completeInterview = validInput && parsed.transcript_complete === true;
  } catch { /* The JSON editor remains usable while input is incomplete. */ }

  useEffect(() => {
    let active = true;
    Promise.all([request<LabConfig>('/config'), request<Record<string, unknown>>('/example')])
      .then(async ([settings, example]) => {
        if (!active) return;
        setConfig(settings);
        setInput(pretty(example));
        setProfile(typeof example.assessment_profile === 'string' ? example.assessment_profile : 'general');
        const runId = new URLSearchParams(location.search).get('run');
        if (runId) {
          const saved = await request<LabView>(`/runs/${encodeURIComponent(runId)}`);
          if (!active) return;
          const serialized = pretty(saved.prepared);
          setInput(serialized);
          setProfile(saved.prepared.assessment_profile);
          setView(saved);
          setStamp(serialized + saved.prepared.assessment_profile);
        }
      })
      .catch((failure: Error) => { if (active) setError(failure.message); })
      .finally(() => { if (active) setBusy(null); });
    return () => { active = false; };
  }, []);

  async function preview() {
    setError(''); setBusy('preview');
    try {
      const snapshot: unknown = JSON.parse(input);
      const next = await request<LabView>('/preview', { snapshot, profile });
      setView(next); setStamp(input + profile); setSelectedTurn(null); setTab('sources');
      const url = new URL(location.href);
      url.searchParams.set('run', next.run_id);
      history.replaceState(null, '', url);
    } catch (failure) { setError(failure instanceof Error ? failure.message : 'Unable to prepare the input.'); }
    finally { setBusy(null); }
  }

  async function run() {
    if (!view || dirty) return;
    setError(''); setBusy('run');
    try {
      const result = await request<LabView>(`/runs/${view.run_id}`, {
        confirm: true, runs: 1, preview_sha256: view.preview_sha256,
      });
      setView(result);
    } catch (failure) {
      const message = failure instanceof Error ? failure.message : 'The assessment request failed.';
      setError(`${message} The preview ID is ${view.run_id}. Use “Check result” before starting another run.`);
    } finally { setBusy(null); }
  }

  async function checkResult() {
    if (!view) return;
    setBusy('loading'); setError('');
    try { setView(await request<LabView>(`/runs/${view.run_id}`)); }
    catch (failure) { setError(failure instanceof Error ? failure.message : 'Unable to retrieve the result.'); }
    finally { setBusy(null); }
  }

  async function prepareRetry() {
    if (!view || dirty || !view.recovery || view.recovery.prepared) return;
    setBusy('preview'); setError('');
    try {
      const next = await request<LabView>(`/runs/${view.run_id}/retry-preview`, {
        confirm: true, runs: 1, preview_sha256: view.preview_sha256,
      });
      const serialized = pretty(next.prepared);
      setInput(serialized); setProfile(next.prepared.assessment_profile);
      setView(next); setStamp(serialized + next.prepared.assessment_profile); setSelectedTurn(null); setTab('requests');
      const url = new URL(location.href); url.searchParams.set('run', next.run_id); history.replaceState(null, '', url);
    } catch (failure) { setError(failure instanceof Error ? failure.message : 'Unable to prepare the retry.'); }
    finally { setBusy(null); }
  }

  async function reloadSettings() {
    setBusy('settings');
    setError('');
    try {
      const settings = await request<LabConfig>('/reload-config', {});
      setConfig(settings);
      if (view && (view.prepared.provider !== settings.provider || view.prepared.model !== settings.model)) {
        setStamp('');
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Unable to reload provider settings.');
    } finally { setBusy(null); }
  }

  function download() {
    if (!view) return;
    const url = URL.createObjectURL(new Blob([pretty(view)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url; link.download = `${view.run_id}.json`; link.click(); URL.revokeObjectURL(url);
  }

  function showTurn(turnId: number) {
    setSelectedTurn(turnId); setInputTab('transcript');
    setTimeout(() => document.getElementById(`turn-${turnId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 0);
  }

  return <div className="assessment-lab">
    <header className="app-header"><a href="/" className="brand">Bedside<span>Assessment lab</span></a>
      <span className="connection">{config ? config.mock ? 'Mock mode · scores unavailable' : `${config.provider} / ${config.model}` : 'Connecting to backend…'}</span></header>
    <main>
      <div className="page-heading"><div><h1>Inspect an assessment.</h1><p>Choose an interview, inspect its context, then run the assessor.</p></div>
        <a className="text-link" href="http://127.0.0.1:8000/coach" target="_blank" rel="noreferrer">Open interview review ↗</a></div>
      {error && <div className="alert error" role="alert">{error}</div>}
      {config && !config.ready && <div className="alert setup-notice" role="status">
        <div><strong>Provider setup required</strong><p>{config.reason || `Add ${config.required_key} to the project .env file.`}</p>
          <details><summary>Configuration example</summary><pre>{`LLM_PROVIDER=${config.provider}\n${config.required_key}=`}</pre><p>Fill the key in your local .env file. You can also select openrouter with OPENROUTER_API_KEY.</p></details></div>
        <button className="secondary" disabled={!!busy} onClick={reloadSettings}>{busy === 'settings' ? 'Reloading…' : 'Reload .env settings'}</button>
      </div>}
      <div className="lab-grid">
        <section className="panel input-panel">
          <div className="panel-heading"><h2>Conversation</h2><div className="small-actions">
            <button className="quiet" disabled={!!busy} onClick={async () => {
              setBusy('loading'); setError('');
              try { const example = await request<Record<string, unknown>>('/example'); setInput(pretty(example)); setProfile(String(example.assessment_profile || 'general')); }
              catch (failure) { setError(failure instanceof Error ? failure.message : 'Unable to load David.'); }
              finally { setBusy(null); }
            }}>Load David</button>
            <button className="quiet" disabled={!!busy} onClick={() => fileInput.current?.click()}>Upload JSON</button>
            <input ref={fileInput} type="file" accept=".json,application/json" hidden onChange={async (event) => {
              const file = event.target.files?.[0]; if (!file) return;
              if (file.size > 250_000) { setError('Choose a JSON file smaller than 250 KB.'); return; }
              try { const text = await file.text(); const data = JSON.parse(text); setInput(text); setError(''); if (typeof data.assessment_profile === 'string') setProfile(data.assessment_profile); }
              catch { setError('The uploaded file contains invalid JSON.'); }
              event.target.value = '';
            }} />
          </div></div>
          <label htmlFor="profile">Assessment focus</label>
          <select id="profile" value={profile} disabled={!!busy} onChange={(event) => setProfile(event.target.value)}>
            {profiles.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
          {profile === 'general' && <p className="profile-notice">General assesses communication and closure only. Select a matching clinical-history profile to include history-taking in the 60% / 15% / 25% final grade.</p>}
          <div className="completion-setting"><label><input type="checkbox" checked={completeInterview} disabled={!!busy || !validInput} onChange={event => {
            setInput(pretty({ ...JSON.parse(input), transcript_complete: event.target.checked ? true : null }));
          }} />This is the complete interview</label><p>Leave unchecked for excerpts. Section and final percentages require a complete interview with supported ratings.</p></div>
          <div className="tabs small-tabs" aria-label="Input view">
            <button className={inputTab === 'json' ? 'active' : ''} onClick={() => setInputTab('json')}>JSON input</button>
            <button disabled={!view} className={inputTab === 'transcript' ? 'active' : ''} onClick={() => setInputTab('transcript')}>Previewed transcript {view && `(${view.prepared.turns.length})`}</button>
          </div>
          {inputTab === 'json' ? <textarea className="json-editor" aria-label="Conversation JSON" spellCheck={false} value={input} disabled={!!busy} onChange={(event) => setInput(event.target.value)} />
            : <ol className="transcript">{view?.prepared.turns.map((turn) => <li id={`turn-${turn.id}`} key={turn.id} className={selectedTurn === turn.id ? 'selected' : ''}>
              <small>{turn.role === 'student' ? 'Student' : 'Patient'} · Turn {turn.id}</small><p>{turn.text}</p>
              {turn.transcription_quality === 'interrupted_or_unverified' && <span className="quality">Interrupted or unverified</span>}
            </li>)}</ol>}
          <div className="input-footer"><button className="secondary" disabled={!!busy || !input.trim()} onClick={preview}>{busy === 'preview' ? 'Preparing…' : 'Preview assessment input'}</button>
            <span>{view && dirty ? 'Input changed · preview again' : view ? `${view.prepared.turns.length} turns prepared` : 'Preview uses no model calls'}</span></div>
        </section>

        <section className="panel context-panel">
          <div className="panel-heading"><div><h2>What the assessor receives</h2><p className="subtle">Selected source summaries, rubric and patient context.</p></div>
            {view && <span className="version">{release?.rubric_version}</span>}</div>
          {dirty && view && <div className="inline-note">Showing the last preview. Preview your changes before running.</div>}
          <div className="tabs" role="tablist" aria-label="Assessment context">{([
            ['sources', `Sources${release ? ` · ${Object.keys(release.reference_context).length}` : ''}`],
            ['rubric', `Rubric${release ? ` · ${Object.keys(release.criteria).length}` : ''}`],
            ['persona', 'Persona'], ['requests', 'Exact model inputs'],
          ] as [Tab, string][]).map(([id, label]) => <button role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => setTab(id)}>{label}</button>)}</div>
          <div className="context-body" role="tabpanel">
            {!release && <div className="empty"><h3>Start with a preview</h3><p>Prepare the conversation to see the exact resources and criteria selected for it.</p></div>}
            {release && tab === 'sources' && <><p className="inline-note">The model receives the summaries below. Source links open the original documents.</p>
              {Object.entries(release.reference_context).map(([id, source]) => <article className="source-card" key={id}>
                <span className="category">{readable(source.purpose)}</span><h3><a href={source.url} target="_blank" rel="noreferrer">{source.title} ↗</a></h3>
                <p>{source.summary}</p><p className="scope">{source.scope_limits}</p>
                <details><summary>Section, version and reuse notes</summary><p>{source.locator}</p><p>{source.version}</p><p>{source.rights}</p></details>
              </article>)}
            </>}
            {release && tab === 'rubric' && Object.entries(release.criteria).map(([id, card]) => <article className="source-card" key={id}>
              <h3>{card.scope}</h3><p>{card.observable}</p><ol className="anchors" start={0}>{card.anchors.map((anchor, i) => <li key={i}>{anchor}</li>)}</ol>
              <details><summary>Applicability and abstention</summary><p>{card.applicability}</p><p>{card.abstain_when}</p><p className="mono">{card.source_ids.join(', ')}</p></details>
            </article>)}
            {release && tab === 'persona' && <><p className="inline-note">This is the full patient persona included in the frozen assessment context.</p><pre>{pretty(release.persona_context)}</pre></>}
            {release && tab === 'requests' && <>
              <p className="inline-note">Requests appear after a model call is attempted. Every turn ID and its order are retained. Unverified speech is masked for grading and review; the original text remains in the transcript.</p>
              {!view?.trace.length && <p className="subtle">Run the assessment to inspect its exact messages.</p>}
              {view?.trace.map((stage, i) => <article className="source-card" key={i}><h3>{readable(stage.stage)}</h3>
                {stage.messages?.map((message, j) => <details key={j}><summary>{message.role} message</summary><pre>{message.content}</pre></details>)}
                <JsonDetails label="Model response" value={stage.output} />
              </article>)}
              <JsonDetails label="Frozen prepared input" value={view?.prepared} />
            </>}
          </div>
        </section>
      </div>

      <section className="panel results-panel" aria-live="polite">
        <div className="panel-heading"><div><h2>Assessment result</h2><p className="subtle">Formative feedback with exact transcript evidence.</p></div><div className="result-actions">
          {view && <button className="quiet" disabled={!!busy} onClick={download}>Download inspection JSON</button>}
          {view && <button className="secondary" disabled={!!busy} onClick={checkResult}>Check result</button>}
          <button aria-describedby="run-reason" disabled={!view || dirty || !!busy || !config?.ready || !!view.report} onClick={run}>{busy === 'run' ? 'Assessing…' : processingFailure ? 'Assessment stopped' : reviewRejected ? 'Grades withheld' : view?.report ? 'Assessment complete' : !config?.ready ? 'Run unavailable · configure provider' : config?.mock ? 'Run mock check' : `Run assessment · up to ${callLimit} ${callLimit === 1 ? 'call' : 'calls'}`}</button>
        </div></div>
        <p id="run-reason" className="run-reason">{!config?.ready ? config?.reason || 'Waiting for provider configuration.' : !view ? 'Preview the input to enable assessment.' : view.requires_preview ? 'The response format changed. Preview the input again before running.' : dirty ? 'The input or provider changed. Preview it again to enable assessment.' : processingFailure ? `The run stopped during ${failedStage || 'model processing'}. Preview again to prepare another run.` : view.report ? 'This run has finished. Preview again to create another run.' : 'Ready to run one assessment.'}</p>
        {view?.recovery?.prepared && <p className="inline-note">{view.recovery.reused_stages.length ? `Reusing saved ${view.recovery.reused_stages.map(readable).join(' and ')} outputs.` : 'No completed stages were available to reuse.'} Running will resume at {readable(view.recovery.from_stage)} with at most {callLimit} new model {callLimit === 1 ? 'call' : 'calls'}. Preparing this retry made no model calls.</p>}
        {busy === 'run' && <div className="running"><span className="spinner" />{view?.recovery?.prepared ? `Resuming at ${readable(view.recovery.from_stage)} using the saved stage outputs.` : 'Checking simulation integrity, scoring criteria and reviewing evidence.'} Each model call can take up to five minutes ({callLimit * 5} minutes for this run).</div>}
        {!view?.report && busy !== 'run' && <p className="empty-result">{!config?.ready ? 'You can inspect the selected resources while provider setup is pending.' : view ? 'The input is ready. Running uses the backend provider configured above.' : 'Preview an interview to enable assessment.'}</p>}
        {view?.report && <>
          {view.requires_preview && <div className="inline-note" role="status"><p>This saved result used an earlier rubric. Preview again to assess required history questions with the updated rules. The saved grades have not been rewritten.</p><button className="secondary" disabled={!!busy} onClick={preview}>Preview updated assessment</button></div>}
          {processingFailure && <div className="alert error validation-error" role="alert">
            <h3>Stopped during {readable(failedStage || 'assessment')}{failedValidation ? ' validation' : ''}</h3>
            <p>{whitespaceLoop ? 'Generation was stopped early because the provider kept emitting whitespace instead of completing the assessment JSON.' : outputLimitReached ? `The ${failedStage || 'model'} response reached its output limit before it was complete.` : failedValidation ? 'The model response could not support a validated assessment.' : providerTimedOut ? `OpenAI did not finish the ${failedStage || 'model'} request before its deadline.` : 'The provider request could not be completed.'} This is a processing failure and supplies no student rating.</p>
            {whitespaceLoop && <p>The stream was closed without an automatic retry. Final token usage may be unavailable; this does not mean the request was free.</p>}
            {outputLimitReached && <p>{providerFailure.output_tokens?.toLocaleString()} output tokens used; saved limit: {providerFailure.max_tokens?.toLocaleString()}. {providerFailure.inferred_from_recorded_usage ? 'Identified from the saved error and token usage. ' : ''}The response format now limits evidence lists and explanation length. {view.requires_preview ? 'Preview the input again to use the updated format.' : 'The token limit is a safety ceiling, not a target response length.'}</p>}
            {view.report.provider_failure?.timeout_seconds && <p>Request timeout: {view.report.provider_failure.timeout_seconds} seconds.</p>}
            {view.recovery && !view.recovery.prepared && <p>Completed {view.recovery.reused_stages.map(readable).join(' and ') || 'stage'} outputs are saved. Prepare a retry to resume at {readable(view.recovery.from_stage)} with at most {view.recovery.model_calls_remaining} new model {view.recovery.model_calls_remaining === 1 ? 'call' : 'calls'}.</p>}
            {view.report.provider_failure?.http_status && <p>Provider HTTP status {view.report.provider_failure.http_status}</p>}
            {view.report.validation_failure?.issues.map((issue, index) => <p key={index} className="mono">{issue.path ? `${issue.path} · ` : ''}{issue.message || readable(issue.type)}</p>)}
            <div className="small-actions">{view.recovery && !view.recovery.prepared && <button className="secondary" disabled={!!busy || dirty} onClick={prepareRetry}>Prepare {readable(view.recovery.from_stage)} retry</button>}<button className="secondary" disabled={!!busy} onClick={preview}>Preview corrected input</button>
              <button className="quiet" onClick={() => { setTab('requests'); document.querySelector('.context-panel')?.scrollIntoView({ behavior: 'smooth' }); }}>Inspect model response</button></div>
          </div>}
          {reviewRejected && <div className="alert error validation-error" role="alert">
            <h3>Automated review withheld the grades</h3>
            <p>The reviewer found insufficient support for the proposed assessment. This result supplies no student grade and does not indicate that the student failed.</p>
            <p>Review findings: {(view.report.review?.reason_codes || view.report.reason_codes.filter(code => code !== 'review_flagged')).map(readable).join(' · ')}.</p>
            <button className="secondary" onClick={() => { setTab('requests'); document.querySelector('.context-panel')?.scrollIntoView({ behavior: 'smooth' }); }}>Inspect grading and review responses</button>
          </div>}
          <div className="report-status"><strong>{processingFailure ? 'Assessment unavailable' : readable(view.report.status)}</strong>{!processingFailure && <span>{view.report.mock ? 'Mock mode · no measured scores' : `Case consistency ${view.report.case_consistency || 'unverified'}`}</span>}</div>
          {!!view.report.reason_codes.length && <p className="inline-note">{outputLimitReached ? 'Response output limit reached' : view.report.reason_codes.map(readable).join(' · ')}</p>}
          {!!view.report.validation_adjustments?.length && <details className="json-details"><summary>Evidence checks and withheld proposals</summary><ul>{view.report.validation_adjustments.map((adjustment, index) => <li key={index}>{adjustment.criterion ? release?.criteria[adjustment.criterion]?.scope || readable(adjustment.criterion) : readable(adjustment.kind)} · {adjustment.reason}</li>)}</ul></details>}
          {!!view.report.excluded_turn_ids?.length && <div className="inline-note">Unverified turns were excluded from grading evidence. Their original text remains available: <span className="small-actions">{view.report.excluded_turn_ids.map(id => <button className="quiet" key={id} onClick={() => showTurn(id)}>Turn {id}</button>)}</span></div>}
          {!!view.report.integrity_observations?.length && <details className="json-details"><summary>Patient information and source-quality observations</summary>{view.report.integrity_observations.map((observation, index) => <p key={index}>{observation.reason}</p>)}</details>}
          <JsonDetails label="Full assessment report" value={view.report} />
        </>}
        {view?.grading && release && <AssessmentGrades key={view.run_id} grading={view.grading} report={view.report} cards={release.criteria} sources={release.reference_context} onShowTurn={showTurn} />}
      </section>
    </main>
  </div>;
}
