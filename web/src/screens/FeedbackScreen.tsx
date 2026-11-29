import { useEffect, useState } from 'react'
import { assessmentReport, isFinalTranscriptText, loadFeedback } from '../api/feedback'
import type { FeedbackView } from '../api/feedback'
import { readSelection } from '../api/patients'
import AssessmentGrades from '../components/AssessmentGrades'
import Button from '../components/ui/Button'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import './feedback.css'

function savedSessionId(): string {
  const linked = new URLSearchParams(window.location.search).get('session')
  if (linked) return linked
  try {
    const saved = JSON.parse(sessionStorage.getItem('medlearn-assessment-report') || 'null')
    return typeof saved?.sessionId === 'string' ? saved.sessionId : ''
  } catch { return '' }
}

const reflectionLabels: Record<string, string> = {
  evidence: 'Evidence for your working diagnosis', went_well: 'What went well', well: 'What went well',
  differently: 'What you would ask differently', confidence: 'Your confidence',
}

export default function FeedbackScreen() {
  const [sessionId, setSessionId] = useState(savedSessionId)
  const [view, setView] = useState<FeedbackView | null>(null)
  const [loading, setLoading] = useState(!!sessionId)
  const [error, setError] = useState('')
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
    setView(null); setError(''); setLoading(!!sessionId)
    setTranscriptOpen(false); setSelectedTurn(null)
    if (sessionId) {
      loadFeedback(sessionId, token)
        .then(result => { if (active) setView(result) })
        .catch((failure: Error) => { if (active) setError(failure.name === 'TimeoutError' ? 'Loading feedback timed out. You can retry loading the saved result.' : failure.message) })
        .finally(() => { if (active) setLoading(false) })
    }
    return () => { active = false }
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

  return <main className="feedback-screen relative min-h-screen overflow-hidden">
    <MeshBackground {...MESH.feedback} />
    <div className="feedback-assessment relative mx-auto flex max-w-[1200px] flex-col gap-5 px-5 py-8 sm:px-8">
      <header className="flex flex-wrap items-center justify-between gap-4"><span className="text-xl font-medium">Revelios</span><Button variant="secondary" to="choose">Choose another patient</Button></header>
      <div><p className="mb-2 text-sm text-primary-deep">Your interview assessment</p><h1 className="m-0 text-4xl font-light">Feedback</h1><p className="mt-3 text-ink-secondary">{view ? `${patient}${view.patient.age == null ? '' : ` · ${view.patient.age} years`}` : 'Feedback from your saved interview'}</p></div>
      {loading && <p role="status" className="glass rounded-card p-6">Loading your saved assessment…</p>}
      {!sessionId && <section className="glass rounded-card p-6"><p>No completed interview is selected.</p><Button to="choose">Choose a patient</Button></section>}
      {error && <section role="alert" className="glass rounded-card p-6"><p className="text-red-700">{error}</p><Button variant="secondary" onClick={() => setReload(value => value + 1)}>Reload saved feedback</Button></section>}
      {view && report && <>
        <section aria-label="Assessment status" className="glass rounded-card p-5">
          <h2 className="mb-2 mt-0 text-lg font-normal">{view.processing?.title || (view.mock ? 'Demonstration mode' : view.grading.percentage !== null ? 'Assessment complete' : 'Assessment finished without a final grade')}</h2>
          <p className="m-0 text-sm text-ink-secondary">{view.processing?.message || (view.mock ? 'This demonstration supplies no measured grades.' : view.grading.percentage !== null ? 'Practice feedback based on this saved interview and the selected rubric.' : view.grading.reason)}</p>
          {!!view.processing?.completed_stages.length && <p className="mb-0 mt-3 text-sm">Finished: {view.processing.completed_stages.join(' → ')}. No assessment is currently running for this result.</p>}
          {!!view.reason_codes.length && <details className="mt-3 text-sm"><summary className="cursor-pointer">Processing details</summary><p>{view.reason_codes.map(code => code.replaceAll('_', ' ')).join(' · ')}</p></details>}
          {view.transcript_policy === 'as_recorded' && <p className="mb-0 mt-3 text-sm">Grading basis: all saved words are considered, including interrupted answers and fragments. Scores describe what this transcript demonstrates; missing words are never assumed.</p>}
          {view.transcript_complete !== true && <p className="mb-0 mt-3 text-sm">{view.transcript_policy === 'as_recorded' ? 'The recording was flagged as incomplete. This does not block grading the saved transcript; the score makes no claim about unsaved speech.' : 'Interview completeness was not confirmed. Absence-based penalties and the overall grade are withheld.'}</p>}
          {view.reason_codes.includes('unreliable_transcription') && <p className="mb-0 mt-3 text-sm">Some saved transcript text is incomplete or could not be matched to a turn. Its words remain visible for inspection.</p>}
          <p className="mb-0 mt-3 text-xs text-ink-mute">Assessment basis: saved conversation and rubric{view.assessment_context.case_context_included ? ', patient case details' : ''}{view.assessment_context.persona_context_included ? ' and patient communication context' : ''}.</p>
        </section>
        <AssessmentGrades key={sessionId} grading={view.grading} report={report} cards={view.rubric} sources={view.sources} onShowTurn={showTurn} turnLabels={turnLabels} />
        <details className="feedback-transcript glass rounded-card" open={transcriptOpen} onToggle={event => setTranscriptOpen(event.currentTarget.open)}>
          <summary className="cursor-pointer p-5 text-lg">Conversation used for this assessment <span className="ml-2 text-sm text-ink-mute">{view.transcript.length} turns</span></summary>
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
        {(view.diagnosis_given || Object.values(view.reflection).some(Boolean)) && <details className="glass rounded-card p-5"><summary className="cursor-pointer text-lg">Your diagnosis and reflection</summary><div className="mt-4 space-y-4">{view.diagnosis_given && <section><h3 className="text-sm font-medium">Your working diagnosis</h3><p className="whitespace-pre-wrap break-words text-sm text-ink-secondary">{view.diagnosis_given}</p></section>}{Object.entries(view.reflection).filter(([, value]) => value).map(([key, value]) => <section key={key}><h3 className="text-sm font-medium">{reflectionLabels[key] || key.replaceAll('_', ' ')}</h3><p className="whitespace-pre-wrap break-words text-sm text-ink-secondary">{value}</p></section>)}</div></details>}
      </>}
    </div>
  </main>
}
