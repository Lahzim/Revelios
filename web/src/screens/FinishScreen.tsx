import { useEffect, useState } from 'react'
import { openInterviewFeedback } from '../app/router'
import { readSelection } from '../api/patients'
import { FeedbackRequestError, loadAssessmentStatus, submitAssessment, transcriptCompleteness } from '../api/feedback'
import type { ProcessingStatus } from '../api/feedback'
import AssessmentLoadingScreen from '../components/feedback/AssessmentLoadingScreen'
import { DiagnosisForm, ReflectionForm } from '../components/feedback/FinishForms'
import { getAnswers } from '../components/feedback/answers'
import Button from '../components/ui/Button'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'

type Pending = { sessionId: string; patientName?: string; patientLeft?: boolean; transcriptComplete: boolean | null; voiceCleanup?: string; body?: { diagnosis: string; reflection: Record<string, string>; transcript_complete: boolean | null } }
function readPending(): Pending | null {
  try { const p = JSON.parse(sessionStorage.getItem('medlearn-assessment-session') || 'null') as Pending | null; return p?.sessionId ? p : null } catch { return null }
}

export default function FinishScreen() {
  const [pending, setPending] = useState(readPending)
  const [phase, setPhase] = useState<'diagnosis' | 'reflection'>(pending?.body ? 'reflection' : 'diagnosis')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [processing, setProcessing] = useState<ProcessingStatus | null>(null)
  const token = readSelection()?.accessToken || ''
  useEffect(() => {
    if (!submitting || !pending?.body) return
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      try {
        const status = await loadAssessmentStatus(pending.sessionId, token)
        if (active && (status.state === 'running' || status.terminal)) setProcessing(status)
      } catch { /* The submission request reports errors; status polling never starts or retries grading. */ }
      if (active) timer = setTimeout(() => void poll(), 2000)
    }
    void poll()
    return () => { active = false; clearTimeout(timer) }
  }, [submitting, pending?.sessionId, !!pending?.body, token])
  if (!pending) return <main className="p-8"><p>No interview is ready for assessment.</p><Button to="choose">Choose a patient</Button></main>

  const submit = async () => {
    if (submitting) return
    setSubmitting(true); setError(''); setProcessing(null)
    let requestStarted = false
    try {
      const a = getAnswers()
      const body = pending.body || { diagnosis: a.diagnosis, reflection: { evidence: a.evidence, went_well: a.well, differently: a.differently, confidence: String(a.conf) }, transcript_complete: await transcriptCompleteness(pending.sessionId, pending.transcriptComplete, readSelection()?.accessToken || '') }
      const frozen = { ...pending, body }
      sessionStorage.setItem('medlearn-assessment-session', JSON.stringify(frozen))
      setPending(frozen)
      requestStarted = true
      const report = await submitAssessment(pending.sessionId, body, readSelection()?.accessToken || '')
      sessionStorage.setItem('medlearn-assessment-report', JSON.stringify({ sessionId: pending.sessionId, patientName: pending.patientName, report }))
      sessionStorage.removeItem('medlearn-assessment-session')
      openInterviewFeedback(pending.sessionId)
    } catch (e) {
      if (requestStarted && e instanceof FeedbackRequestError && e.status === 503) openInterviewFeedback(pending.sessionId)
      else setError(`Could not finish the assessment: ${e instanceof Error ? e.message : 'Unknown error'}. You can retry.`)
    }
    finally { setSubmitting(false) }
  }

  if (submitting) return <AssessmentLoadingScreen submitting status={processing} patient={pending.patientName} />

  const idx = phase === 'diagnosis' ? 0 : 1

  return <div className="relative min-h-screen overflow-hidden leading-[normal]">
    <MeshBackground {...MESH.finish} />
    <header className="relative mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-4 px-6 py-5">
      <span className="text-[20px] font-medium tracking-[-0.4px]">Revelios</span>
      <ol aria-label="Finish steps" className="glass m-0 flex list-none items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[14px] sm:px-3.5">
        {['Diagnosis', 'Reflection', 'Feedback'].map((label, i) => (
          <li
            key={label}
            aria-current={i === idx ? 'step' : undefined}
            className={`flex items-center gap-2 ${i === idx ? 'font-normal text-ink' : 'font-light text-ink-mute'}`}
          >
            <span
              className={`flex size-[22px] items-center justify-center rounded-full text-[12px] font-normal ${
                i <= idx ? 'bg-primary text-white' : 'bg-hairline text-ink-mute'
              }`}
            >
              {i < idx ? '✓' : i + 1}
            </span>
            {label}
            {i < 2 && (
              <span aria-hidden="true" className="hidden text-hairline-input sm:inline">
                ···
              </span>
            )}
          </li>
        ))}
      </ol>
      <span className="text-[14px] text-ink-secondary">{pending.patientName || 'Patient'}</span>
    </header>
    <main className="relative mx-auto flex max-w-[1040px] flex-col gap-4 px-6 py-10">
      {pending.patientLeft && <p role="status" className="rounded-card bg-white/80 p-4">The patient ended the interview. You can still submit your assessment.</p>}
      {pending.transcriptComplete === false && <p role="status" className="rounded-card bg-white/80 p-4">The recording may contain gaps or interrupted answers. Assessment will use all saved words as recorded and will not assume missing speech.</p>}
      {(pending.voiceCleanup === 'unavailable' || pending.voiceCleanup === 'failed') && <p role="alert" className="rounded-card bg-white/80 p-4">The local voice connection closed, but server-side call cleanup could not be confirmed. Submitting will retry cleanup; check server logs and usage.</p>}
      {error && <p role="alert" className="rounded-card bg-white/80 p-4 text-red-700">{error}</p>}
      {pending.body ? <div className="glass rounded-card p-8"><h2 className="mt-0 text-xl font-normal">Your answers are saved</h2><p>Continue with the same saved answers to retrieve a result or retry an unfinished assessment.</p><Button onClick={() => void submit()}>{error ? 'Retry assessment' : 'Continue assessment'}</Button></div>
        : phase === 'diagnosis' ? <DiagnosisForm finish className="[animation-duration:.5s]" onNext={() => setPhase('reflection')} />
        : <><Button variant="secondary" className="self-start" onClick={() => setPhase('diagnosis')} disabled={submitting}>Edit diagnosis</Button><fieldset disabled={submitting} className="m-0 border-0 p-0"><ReflectionForm finish className="[animation-duration:.5s]" onNext={() => void submit()} /></fieldset></>}
    </main>
  </div>
}
