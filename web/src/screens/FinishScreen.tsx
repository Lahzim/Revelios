import { useEffect, useState } from 'react'
import { navigate } from '../app/router'
import { readSelection } from '../api/patients'
import { loadAssessmentStatus, submitAssessment, transcriptCompleteness } from '../api/feedback'
import type { ProcessingStatus } from '../api/feedback'
import { DiagnosisForm, ReflectionForm } from '../components/feedback/FinishForms'
import { getAnswers } from '../components/feedback/answers'
import Button from '../components/ui/Button'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'

type Pending = { sessionId: string; patientName?: string; transcriptComplete: boolean | null; voiceCleanup?: string; body?: { diagnosis: string; reflection: Record<string, string>; transcript_complete: boolean | null } }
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
    try {
      const a = getAnswers()
      const body = pending.body || { diagnosis: a.diagnosis, reflection: { evidence: a.evidence, went_well: a.well, differently: a.differently, confidence: String(a.conf) }, transcript_complete: await transcriptCompleteness(pending.sessionId, pending.transcriptComplete, readSelection()?.accessToken || '') }
      const frozen = { ...pending, body }
      sessionStorage.setItem('medlearn-assessment-session', JSON.stringify(frozen))
      setPending(frozen)
      const report = await submitAssessment(pending.sessionId, body, readSelection()?.accessToken || '')
      sessionStorage.setItem('medlearn-assessment-report', JSON.stringify({ sessionId: pending.sessionId, patientName: pending.patientName, report }))
      sessionStorage.removeItem('medlearn-assessment-session')
      const feedbackUrl = new URL(window.location.href)
      feedbackUrl.searchParams.set('session', pending.sessionId)
      history.replaceState(null, '', feedbackUrl)
      navigate('feedback')
    } catch (e) { setError(`Could not finish the assessment: ${e instanceof Error ? e.message : 'Unknown error'}. You can retry.`) }
    finally { setSubmitting(false) }
  }

  return <div className="relative min-h-screen overflow-hidden">
    <MeshBackground {...MESH.finish} />
    <header className="relative mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-4 px-6 py-5"><span className="text-xl font-medium">Revelios</span><span className="text-sm text-ink-secondary">{pending.patientName || 'Patient'} · {phase === 'diagnosis' ? 'Diagnosis' : 'Reflection'}</span></header>
    <main className="relative mx-auto flex max-w-[1040px] flex-col gap-4 px-6 py-10">
      {pending.transcriptComplete === false && <p role="status" className="rounded-card bg-white/80 p-4">The recording may contain gaps or interrupted answers. Assessment will use all saved words as recorded and will not assume missing speech.</p>}
      {(pending.voiceCleanup === 'unavailable' || pending.voiceCleanup === 'failed') && <p role="alert" className="rounded-card bg-white/80 p-4">The local voice connection closed, but server-side call cleanup could not be confirmed. Submitting will retry cleanup; check server logs and usage.</p>}
      {error && <p role="alert" className="rounded-card bg-white/80 p-4 text-red-700">{error}</p>}
      {pending.body ? <div className="glass rounded-card p-8"><h2 className="mt-0 text-xl font-normal">{submitting ? processing?.title || 'Assessment request in progress' : 'Your answers are saved'}</h2><p>{submitting ? processing?.message || 'Waiting for the server to assess your saved transcript. Your answers are saved for this request.' : 'No request is running in this page. Continue with the same saved answers to retrieve a result or retry an unfinished assessment.'}</p>{processing?.completed_stages.length ? <p className="text-sm text-ink-secondary">Finished: {processing.completed_stages.join(' → ')}</p> : null}<Button onClick={() => void submit()} disabled={submitting}>{submitting ? 'Waiting for result…' : error ? 'Retry assessment' : 'Continue assessment'}</Button></div>
        : phase === 'diagnosis' ? <DiagnosisForm finish onNext={() => setPhase('reflection')} />
        : <><Button variant="secondary" className="self-start" onClick={() => setPhase('diagnosis')} disabled={submitting}>Edit diagnosis</Button><fieldset disabled={submitting} className="m-0 border-0 p-0"><ReflectionForm finish onNext={() => void submit()} /></fieldset></>}
      {submitting && <p role="status">{processing?.terminal ? 'Opening the saved assessment result…' : 'Please wait for the server result. Each assessment stage can take up to five minutes.'}</p>}
    </main>
  </div>
}
