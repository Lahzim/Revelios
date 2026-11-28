import { useEffect, useState } from 'react'
import { assessmentReport, FeedbackRequestError, isFinalTranscriptText, loadAssessmentStatus, loadFeedback, retryRejectedAssessment } from '../api/feedback'
import type { FeedbackView, ProcessingStatus } from '../api/feedback'
import { readSelection } from '../api/patients'
import AssessmentGrades from '../components/AssessmentGrades'
import AssessmentLoadingScreen from '../components/feedback/AssessmentLoadingScreen'
import FeedbackOverview from '../components/feedback/FeedbackOverview'
import PatientComfort from '../components/feedback/PatientComfort'
import SessionProgress from '../components/feedback/SessionProgress'
import Button from '../components/ui/Button'
import './feedback.css'

function savedSessionId(): string {
  const linked = new URLSearchParams(window.location.search).get('session')
  if (linked) return linked
  try {
    const saved = JSON.parse(sessionStorage.getItem('medlearn-assessment-report') || 'null')
    return typeof saved?.sessionId === 'string' ? saved.sessionId : ''
  } catch { return '' }
}

function canRetrySession(id: string): boolean {
  try {
    const pending = JSON.parse(sessionStorage.getItem('medlearn-assessment-session') || 'null')
    return pending?.sessionId === id && !!pending.body
  } catch { return false }
}

const reflectionLabels: Record<string, string> = {
  evidence: 'Evidence for your working diagnosis', went_well: 'What went well', well: 'What went well',
  differently: 'What you would ask differently', confidence: 'Your confidence',
}

export default function FeedbackScreen() {
  const [sessionId, setSessionId] = useState(savedSessionId)
  const [view, setView] = useState<FeedbackView | null>(null)
  const [loading, setLoading] = useState(!!sessionId)
  const [processing, setProcessing] = useState<ProcessingStatus | null>(null)
  const [error, setError] = useState('')
  const [retrying, setRetrying] = useState(false)
  const [retryError, setRetryError] = useState('')
  const [reload, setReload] = useState(0)
  const [transcriptOpen, setTranscriptOpen] = useState(false)
  const [selectedTurn, setSelectedTurn] = useState<number | null>(null)
  const token = readSelection()?.accessToken || ''

  useEffect(() => {
    const update = () => setSessionId(savedSessionId())
    window.addEventListener('popstate', update)
    return () => window.removeEventListener('popstate', update)
  }, [])

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined
    setView(null); setError(''); setLoading(!!sessionId); setProcessing(null)
    setTranscriptOpen(false); setSelectedTurn(null)
    const fail = (failure: unknown) => {
      if (!active) return
      const message = failure instanceof Error ? failure.message : 'The saved feedback could not be loaded.'
      setError(failure instanceof Error && failure.name === 'TimeoutError' ? 'Loading feedback timed out. You can retry loading the saved result.' : message)
      setLoading(false)
    }
    const showResult = (result: FeedbackView) => {
      if (!active) return
      setView(result)
      setLoading(false)
    }
    const checkProgress = async () => {
      try {
        const status = await loadAssessmentStatus(sessionId, token)
        if (!active) return
        setProcessing(status)
        if (status.state === 'running') {
          timer = setTimeout(() => void checkProgress(), 2000)
        } else if (status.terminal) {
          showResult(await loadFeedback(sessionId, token))
        } else {
          fail(new Error(status.message))
        }
      } catch (failure) { fail(failure) }
    }
    if (sessionId) {
      void loadFeedback(sessionId, token).then(showResult).catch((failure: unknown) => {
        if (!active) return
        if (failure instanceof FeedbackRequestError && failure.status === 409) void checkProgress()
        else fail(failure)
      })
    }
    return () => { active = false; clearTimeout(timer) }
  }, [sessionId, token, reload])

  const showTurn = (id: number) => {
    setTranscriptOpen(true); setSelectedTurn(id)
    requestAnimationFrame(() => {
      const element = document.getElementById(`assessment-turn-${id}`)
      element?.scrollIntoView({ block: 'center', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
      element?.focus({ preventScroll: true })
    })
  }

  const report = view ? assessmentReport(view) : null
  const turnLabels = Object.fromEntries(view?.transcript.map((turn, index) => [turn.id, index + 1]) || [])
  const patient = view?.patient.name || 'Patient'
  const retry = async () => {
    if (retrying) return
    setRetrying(true); setRetryError('')
    try {
      await retryRejectedAssessment(sessionId, token)
      setReload(value => value + 1)
    } catch (failure) {
      setRetryError(failure instanceof Error ? failure.message : 'Could not retry the saved assessment.')
    } finally {
      setRetrying(false)
    }
  }

  if (loading) return <AssessmentLoadingScreen status={processing} />

  return <main className="feedback-screen assessment-canvas">
    <div className="feedback-assessment">
      <header className="feedback-header">
        <span className="feedback-wordmark">Revelios</span>
        <nav aria-label="Practice" className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" className="feedback-new-patient" to="progress">My progress</Button>
          <Button variant="secondary" className="feedback-new-patient" to="choose">Choose another patient <span aria-hidden="true">↗</span></Button>
        </nav>
      </header>
      <div className="feedback-heading">
        <div><h1>Interview feedback</h1><p>{view ? `${patient}${view.patient.age == null ? '' : ` · ${view.patient.age} years`}` : 'Feedback from your saved interview'}</p></div>
        {view && !!view.transcript.length && <button type="button" className="feedback-transcript-link" onClick={() => showTurn(view.transcript[0].id)}>View transcript <span aria-hidden="true">↓</span></button>}
      </div>
      {!sessionId && <section className="feedback-message"><p>No completed interview is selected.</p><Button to="choose">Choose a patient</Button></section>}
      {error && <section role="alert" className="feedback-message"><p className="text-red-700">{error}</p><Button variant="secondary" onClick={() => setReload(value => value + 1)}>Reload saved feedback</Button></section>}
      {view && report && <>
        {view.reason_codes.includes('provider_request_rejected') && <section className="feedback-message">
          <p>The assessment service rejected the request before grading. The displayed 70% defaults are provisional.</p>
          <Button variant="secondary" disabled={retrying} onClick={() => void retry()}>{retrying ? 'Assessing saved interview…' : 'Retry saved interview'}</Button>
          {retryError && <p role="alert" className="text-red-700">{retryError}</p>}
        </section>}
        <FeedbackOverview view={view} />
        {view.reason_codes.includes('assessment_interrupted') && <div className="feedback-message">
          <p>The assessment stopped before it produced a reviewed result. Your saved transcript is available below.</p>
          {canRetrySession(sessionId) && <Button variant="secondary" to="finish">Retry this assessment</Button>}
        </div>}
        {view.transcript_complete !== true && <p className="feedback-recording-note">{view.transcript_policy === 'as_recorded' ? 'Some speech may be missing. The grades reflect the words saved in the transcript.' : 'Interview completeness could not be confirmed.'}</p>}
        {view.comfort && <PatientComfort comfort={view.comfort} onShowTurn={showTurn} turnLabels={turnLabels} />}
        <AssessmentGrades key={sessionId} presentation="feedback" grading={view.grading} report={report} cards={view.rubric} sources={view.sources} onShowTurn={showTurn} turnLabels={turnLabels} />
        <details className="feedback-panel feedback-transcript" open={transcriptOpen} onToggle={event => setTranscriptOpen(event.currentTarget.open)}>
          <summary>Interview transcript <span>{view.transcript.length} {view.transcript.length === 1 ? 'turn' : 'turns'}</span></summary>
          <ol className="m-0 flex list-none flex-col gap-3 p-5 pt-0">{view.transcript.map((turn, index) => {
            const fragment = !isFinalTranscriptText(turn)
            const unverified = view.excluded_turn_ids.includes(turn.id) || (view.transcript_policy !== 'as_recorded' && fragment)
            return <li id={`assessment-turn-${turn.id}`} tabIndex={-1} key={turn.id} className={`rounded-card border p-4 ${selectedTurn === turn.id ? 'border-primary bg-pale-soft ring-2 ring-primary/20' : 'border-hairline bg-white/70'}`}>
              <div className="mb-2 flex flex-wrap items-center gap-3 text-sm"><strong className="font-medium">{turn.role === 'student' ? 'You' : patient}</strong><span className="text-ink-mute">Turn {index + 1}</span>{(unverified || fragment) && <span className="rounded-full bg-canvas-cream px-2 py-1 text-xs text-ink-secondary">{view.transcript_policy === 'as_recorded' ? turn.delivery_status === 'interrupted' ? 'Interrupted · included' : 'Recording limitation · included' : 'Unverified'}</span>}</div>
              <p className="m-0 whitespace-pre-wrap break-words text-sm leading-relaxed">{turn.text}</p>
            </li>
          })}</ol>
          {!view.transcript.length && <p className="px-5 pb-5">No transcript turns were saved for this assessment.</p>}
        </details>
        {(view.diagnosis_given || Object.values(view.reflection).some(Boolean)) && <details className="feedback-panel"><summary>Your diagnosis and reflection</summary><div className="feedback-panel-body">{view.diagnosis_given && <section><h3>Your working diagnosis</h3><p className="whitespace-pre-wrap break-words">{view.diagnosis_given}</p></section>}{Object.entries(view.reflection).filter(([, value]) => value).map(([key, value]) => <section key={key}><h3>{reflectionLabels[key] || key.replaceAll('_', ' ')}</h3><p className="whitespace-pre-wrap break-words">{value}</p></section>)}</div></details>}
        <details className="feedback-panel feedback-method">
          <summary>How this interview was assessed</summary>
          <div className="feedback-panel-body">
            <p>The assessment uses your saved transcript and the rubric{view.assessment_context.case_context_included ? ', with patient case details' : ''}{view.assessment_context.persona_context_included ? ' and communication context' : ''}. Open a criterion to see its scoring guide and sources.</p>
            {view.transcript_policy === 'as_recorded' && <p>Interrupted answers and fragments count as recorded. The assessment only considers words that were saved.</p>}
            {view.reason_codes.includes('unreliable_transcription') && <p>Some transcript text could not be verified or matched to a turn. You can still read it in the transcript.</p>}
            {view.processing && <p><strong>{view.processing.title}.</strong> {view.processing.message}</p>}
            {!!view.reason_codes.length && <p>Processing details: {view.reason_codes.map(code => code.replaceAll('_', ' ')).join(' · ')}.</p>}
          </div>
        </details>
        <SessionProgress sessionId={sessionId} />
      </>}
    </div>
  </main>
}
