import { useEffect, useState } from 'react'
import { loadPracticeProgress, type PracticeAttempt, type PracticeProgress, type PracticeScore, type PracticeSection, type PracticeStatus } from '../api/feedback'
import { localStudentId, readSelection } from '../api/patients'
import { openInterviewFeedback } from '../app/router'
import Button from '../components/ui/Button'
import './progress.css'

const sections: { id: PracticeSection; label: string }[] = [
  { id: 'communication', label: 'Communication' },
  { id: 'history', label: 'History-taking' },
  { id: 'closure', label: 'Closure' },
]
type Metric = PracticeSection | 'overall'
const metrics: { id: Metric; label: string }[] = [{ id: 'overall', label: 'Overall' }, ...sections]

const statusText: Record<PracticeStatus, string> = {
  available: 'Reviewed', provisional: 'Provisional', unavailable: 'Score unavailable',
  processing: 'Assessment running', demo: 'Demo interview', partial: 'Partial evidence', not_applicable: 'Not applicable',
}
const scoreText = (value: number | null | undefined) => value == null ? '—' : `${value}%`
const patientName = (attempt: PracticeAttempt) => attempt.patient_name || 'Practice patient'
const dates = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

function interviewDate(value: string) {
  const parsed = new Date(value.includes('T') ? value : value.replace(' ', 'T') + 'Z')
  return Number.isNaN(parsed.getTime()) ? 'Date unavailable' : dates.format(parsed)
}

function interviewMeta(attempt: PracticeAttempt) {
  const date = interviewDate(attempt.finished_at)
  return attempt.mode ? `${date} · ${attempt.mode === 'voice' ? 'Voice interview' : 'Text interview'}` : date
}

function metricScore(attempt: PracticeAttempt, metric: Metric): PracticeScore {
  return metric === 'overall' ? attempt : attempt.sections.find(section => section.id === metric)
    ?? { percentage: null, status: attempt.percentage == null ? attempt.status : 'unavailable' }
}

function ScoreHistory({ attempts, metric, onMetric, activeId, onInterview }: {
  attempts: PracticeAttempt[]; metric: Metric; onMetric: (metric: Metric) => void
  activeId: string; onInterview: (id: string) => void
}) {
  const points = attempts.slice(0, 10).reverse()
  return <section className="progress-panel progress-chart" aria-labelledby="score-history-heading">
    <div className="progress-panel-heading">
      <div><h2 id="score-history-heading">Score history</h2><p>Select an interview to see its breakdown.</p></div>
      <span className="progress-range">{points.length} recent {points.length === 1 ? 'interview' : 'interviews'}</span>
    </div>
    <div className="progress-metrics" role="group" aria-label="Score to chart">
      {metrics.map(item => <button type="button" key={item.id} aria-pressed={metric === item.id} onClick={() => onMetric(item.id)}>{item.label}</button>)}
    </div>
    <div className="progress-chart-body">
      <div className="progress-axis" aria-hidden="true"><span>100%</span><span>75%</span><span>50%</span><span>25%</span><span>0%</span></div>
      <div className="progress-plot-wrap" aria-label={`${metrics.find(item => item.id === metric)?.label} scores in interview order`} role="group">
        <div className="progress-plot" style={{ gridTemplateColumns: `repeat(${points.length}, minmax(0, 1fr))` }}>
          {points.map(attempt => {
            const score = metricScore(attempt, metric)
            const label = [patientName(attempt), interviewDate(attempt.finished_at), score.percentage == null ? null : `${score.percentage}%`, statusText[score.status]].filter(Boolean).join(', ')
            return <button type="button" key={attempt.session_id} className="progress-point" data-status={score.status}
              data-no-score={score.percentage == null} aria-label={label} title={label} aria-pressed={activeId === attempt.session_id}
              onClick={() => onInterview(attempt.session_id)}>
              <span className="progress-bar" style={{ height: `${score.percentage ?? 0}%` }} aria-hidden="true" />
              {activeId === attempt.session_id && score.percentage != null && <span className="progress-point-value" aria-hidden="true"
                style={{ bottom: `min(calc(${score.percentage}% + 6px), calc(100% - 24px))` }}>{scoreText(score.percentage)}</span>}
            </button>
          })}
        </div>
        <div className="progress-chart-limits" data-single={points.length === 1} aria-hidden="true">{points.length > 1 && <span>Earlier</span>}<span>Most recent</span></div>
      </div>
    </div>
    <div className="progress-legend" aria-label="Chart legend">
      <span><i className="progress-key reviewed" />Reviewed</span>
      <span><i className="progress-key provisional" />Provisional</span>
      <span><i className="progress-key unscored" />No score</span>
    </div>
  </section>
}

function InterviewDetails({ attempt }: { attempt: PracticeAttempt }) {
  const available = sections.map(({ id, label }) => ({ label, score: metricScore(attempt, id) }))
  return <section id="progress-selected-interview" className="progress-panel progress-detail" aria-label="Selected interview">
    <div className="progress-panel-heading"><div><h2>{patientName(attempt)}</h2><p>{interviewMeta(attempt)}</p></div></div>
    <div className="progress-detail-score" aria-live="polite"><strong>{scoreText(attempt.percentage)}</strong><span>{statusText[attempt.status]}</span></div>
    <dl className="progress-breakdown">
      {available.map(({ label, score }) => <div key={label}>
        <dt>{label}</dt><dd>{scoreText(score.percentage)}{score.status === 'provisional' && <small>Provisional</small>}</dd>
      </div>)}
    </dl>
    {attempt.comfort && <div className="progress-comfort">
      <div><span>Patient comfort</span><strong>{attempt.comfort.start}/10 <span aria-hidden="true">→</span><span className="sr-only"> to </span> {attempt.comfort.end}/10</strong></div>
      <p>{attempt.comfort.patient_left ? 'The patient ended the interview.' : 'Simulated patient reaction, separate from the score.'}</p>
    </div>}
    {attempt.has_feedback && <Button variant="secondary" className="progress-detail-link" onClick={() => openInterviewFeedback(attempt.session_id)}>Open interview feedback</Button>}
  </section>
}

function InterviewHistory({ view, activeId, onInterview }: { view: PracticeProgress; activeId: string; onInterview: (id: string) => void }) {
  const [all, setAll] = useState(false)
  const shown = all ? view.attempts : view.attempts.slice(0, 6)
  return <section className="progress-panel progress-history" aria-labelledby="interview-history-heading">
    <div className="progress-panel-heading">
      <div><h2 id="interview-history-heading">Interview history</h2>
      <p>{view.attempts.length < view.total ? `Showing ${shown.length} of ${view.total} saved interviews, most recent first.` : `${view.total} saved ${view.total === 1 ? 'interview' : 'interviews'}`}</p></div>
    </div>
    <ul>
      {shown.map(attempt => <li key={attempt.session_id} data-selected={activeId === attempt.session_id}>
        <button className="progress-history-select" type="button" aria-pressed={activeId === attempt.session_id}
          onClick={() => onInterview(attempt.session_id)}><strong>{patientName(attempt)}</strong><span>{interviewMeta(attempt)}</span></button>
        <span className="progress-history-score"><strong>{scoreText(attempt.percentage)}</strong><small>{statusText[attempt.status]}</small></span>
        {attempt.has_feedback && <button type="button" className="progress-text-link" aria-label={`Open feedback for ${patientName(attempt)}`}
          onClick={() => openInterviewFeedback(attempt.session_id)}>Feedback <span aria-hidden="true">↗</span></button>}
      </li>)}
    </ul>
    {view.attempts.length > 6 && <button type="button" className="progress-text-link progress-history-more" onClick={() => setAll(value => !value)}>
      {all ? 'Show fewer interviews' : `Show all ${view.attempts.length} recent interviews`}
    </button>}
  </section>
}

export default function ProgressScreen() {
  const [identity] = useState(() => readSelection() ?? { studentId: localStudentId(), accessToken: '' })
  const [view, setView] = useState<PracticeProgress | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [metric, setMetric] = useState<Metric>('overall')
  const [selectedId, setSelectedId] = useState('')

  useEffect(() => {
    let active = true
    void loadPracticeProgress(identity.studentId, identity.accessToken).then(data => {
      if (active) setView(data)
    }).catch(() => {
      if (active) setError('Your practice history could not be loaded. Try again.')
    })
    return () => { active = false }
  }, [identity, retry])

  const latest = view?.attempts[0]
  const selected = view?.attempts.find(attempt => attempt.session_id === selectedId) ?? latest
  const reviewed = view?.attempts.flatMap(attempt => attempt.status === 'available' && attempt.percentage !== null ? [attempt.percentage] : []) ?? []
  const best = reviewed.length ? Math.max(...reviewed) : null

  return <div className="progress-screen"><div className="progress-layout">
    <header className="progress-header"><a href="#home" className="progress-wordmark">Revelios</a><Button variant="dark" to="choose">Start an interview</Button></header>
    <main className="progress-main">
      <div className="progress-heading"><h1>Practice progress</h1><p>See how your interview scores change and revisit feedback from past attempts.</p></div>
      {error ? <section className="progress-panel progress-state" role="alert"><h2>Couldn’t load progress</h2><p>{error}</p>
        <Button variant="secondary" onClick={() => { setError(''); setRetry(value => value + 1) }}>Try again</Button></section>
        : !view ? <p className="progress-panel progress-state" role="status">Loading your interview history…</p>
          : !latest || !selected ? <section className="progress-panel progress-state"><h2>No saved interviews yet</h2>
            <p>Complete an interview and submit it for assessment to see your progress here.</p><Button to="choose">Choose a patient</Button></section>
            : <>
              <dl className="progress-stats">
                <div><dt>Interviews completed</dt><dd>{view.total}</dd><dd className="progress-stat-caption">Submitted for assessment</dd></div>
                <div className="progress-stat-current"><dt>Latest interview score</dt><dd>{scoreText(latest.percentage)}</dd><dd className="progress-stat-caption">{statusText[latest.status]}</dd></div>
                <div><dt>Best reviewed score</dt><dd>{scoreText(best)}</dd><dd className="progress-stat-caption">{best == null ? 'No reviewed scores yet' : 'From your recent interviews'}</dd></div>
              </dl>
              <div className="progress-analysis">
                <ScoreHistory attempts={view.attempts} activeId={selected.session_id} onInterview={setSelectedId} metric={metric} onMetric={setMetric} />
                <InterviewDetails attempt={selected} />
              </div>
              <InterviewHistory view={view} activeId={selected.session_id} onInterview={id => {
                setSelectedId(id)
                document.getElementById('progress-selected-interview')?.scrollIntoView({ block: 'nearest' })
              }} />
            </>}
    </main>
  </div></div>
}
