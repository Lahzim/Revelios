import { useEffect, useState } from 'react'
import { openInterviewFeedback } from '../app/router'
import { PATIENTS, readSelection } from '../api/patients'
import { FeedbackRequestError, loadAssessmentStatus, submitAssessment, transcriptCompleteness } from '../api/feedback'
import type { ProcessingStatus } from '../api/feedback'
import AssessmentLoadingScreen from '../components/feedback/AssessmentLoadingScreen'
import { DiagnosisForm, ReflectionForm } from '../components/feedback/FinishForms'
import { getAnswers } from '../components/feedback/answers'
import Button from '../components/ui/Button'
import Logo from '../components/ui/Logo'
import StaticBackground from '../components/ui/StaticBackground'
import Stepper from '../components/ui/Stepper'
import TactileButton from '../components/ui/TactileButton'

type Pending = { sessionId: string; patientName?: string; patientLeft?: boolean; durationSec?: number; transcriptComplete: boolean | null; voiceCleanup?: string; body?: { diagnosis: string; reflection: Record<string, string>; transcript_complete: boolean | null } }
function readPending(): Pending | null {
  try { const p = JSON.parse(sessionStorage.getItem('medlearn-assessment-session') || 'null') as Pending | null; return p?.sessionId ? p : null } catch { return null }
}

export default function FinishScreen() {
  const [pending, setPending] = useState(readPending)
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
    if (!pending.body && !getAnswers().diagnosis.trim()) {
      setError('Add your most likely diagnosis first.')
      document.getElementById('finish-diagnosis')?.focus()
      return
    }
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

  const name = pending.patientName || 'your patient'
  const photo = PATIENTS.find((p) => p.name === pending.patientName)?.photo
  const s = pending.durationSec
  const length = s == null ? '' : ` for ${s < 60 ? '' : `${Math.floor(s / 60)} min `}${s % 60} s`

  return <div className="relative min-h-screen overflow-hidden bg-white leading-[normal]">
    <StaticBackground />
    <header className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center justify-between gap-6 px-6 py-[18px]">
      <Logo />
      <Stepper active={2} className="min-w-0 flex-[0_1_520px]" />
      <span aria-hidden="true" className="hidden w-[120px] lg:block" />
    </header>
    <main className="relative mx-auto box-border flex max-w-[1200px] flex-col gap-6 px-6 pt-7 pb-[72px]">
      <div className="flex items-center gap-4">
        {photo && <img src={photo} alt="" className="size-14 flex-none rounded-full bg-pale-soft object-cover shadow-[0_0_0_3px_#fff]" />}
        <div className="flex flex-col gap-0.5">
          <h1 className="m-0 text-[clamp(32px,4vw,44px)] leading-tight font-light tracking-[-0.023em]">Before your assessment</h1>
          <p className="m-0 text-[17px] text-ink-secondary">You talked with {name}{length}. {!pending.body && 'Two short steps, side by side.'}</p>
        </div>
      </div>
      {pending.patientLeft && <p role="status" className="rounded-card bg-white/80 p-4">The patient ended the interview. You can still submit your assessment.</p>}
      {pending.transcriptComplete === false && <p role="status" className="rounded-card bg-white/80 p-4">The recording may contain gaps or interrupted answers. Assessment will use all saved words as recorded and will not assume missing speech.</p>}
      {(pending.voiceCleanup === 'unavailable' || pending.voiceCleanup === 'failed') && <p role="alert" className="rounded-card bg-white/80 p-4">The local voice connection closed, but server-side call cleanup could not be confirmed. Submitting will retry cleanup; check server logs and usage.</p>}
      {error && <p role="alert" className="rounded-card bg-white/80 p-4 text-red-700">{error}</p>}
      {pending.body ? <div className="glass rounded-card p-8"><h2 className="mt-0 text-xl font-normal">Your answers are saved</h2><p>Continue with the same saved answers to retrieve a result or retry an unfinished assessment.</p><Button onClick={() => void submit()}>{error ? 'Retry assessment' : 'Continue assessment'}</Button></div>
        : <>
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2"><DiagnosisForm /><ReflectionForm /></div>
          <div className="flex flex-wrap items-center justify-end gap-4">
            <span className="text-sm text-ink-secondary">Your answers are saved with your assessment.</span>
            <TactileButton className="min-h-[58px]! px-[30px]! text-lg!" onClick={() => void submit()}>Get my assessment <span aria-hidden="true">→</span></TactileButton>
          </div>
        </>}
    </main>
  </div>
}
