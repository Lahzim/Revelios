import { useRef, useState } from 'react'
import { navigate } from '../app/router'
import { PATIENTS, readSelection } from '../api/patients'
import { resetAnswers } from '../components/feedback/answers'
import Conversation from '../components/practise/Conversation'
import PatientFile from '../components/practise/PatientFile'
import Button from '../components/ui/Button'
import Logo from '../components/ui/Logo'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import type { TranscriptLine } from '../types'

type Pending = { text: string; eventId: string }
export default function BedrockTextScreen() {
  const [selection] = useState(readSelection)
  const patient = PATIENTS.find((p) => p.id === selection?.persona)
  const [sessionId, setSessionId] = useState('')
  const [lines, setLines] = useState<TranscriptLine[]>([])
  const [message, setMessage] = useState('')
  const [pending, setPending] = useState<Pending | null>(null)
  const [patientLeft, setPatientLeft] = useState(false)
  const [busy, setBusy] = useState(false)
  const lock = useRef(false)
  const [error, setError] = useState('')
  const [logs, setLogs] = useState<string[]>([])
  const log = (text: string) => setLogs((lines) => [`${new Date().toLocaleTimeString()} ${text}`, ...lines].slice(0, 30))
  const post = async (url: string, body: object) => {
    const res = await fetch('/api' + url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Medlearn-Token': selection?.accessToken || '' }, body: JSON.stringify(body), signal: AbortSignal.timeout(75000) })
    const data = await res.json()
    if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : `Request failed (HTTP ${res.status})`)
    return data
  }
  const start = async () => {
    if (!selection || lock.current) return
    lock.current = true; setBusy(true); setError('')
    try {
      const data = await post('/sessions', { student_id: selection.studentId, case_id: 'chest_tightness_draft', persona_id: selection.persona, mode: 'text', track_comfort: true })
      setSessionId(data.session_id); log('Text session created.')
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not start the session.') }
    finally { lock.current = false; setBusy(false) }
  }
  const send = async (retry?: Pending) => {
    if (!sessionId || patientLeft || lock.current || (!retry && (!message.trim() || pending))) return
    const item = retry || { text: message.trim(), eventId: crypto.randomUUID() }
    if (!retry) { setLines((v) => [...v, { role: 'student', text: item.text, t: '' }]); setMessage('') }
    setPending(item); setError(''); lock.current = true; setBusy(true); const t = performance.now()
    try {
      const result = await post(`/sessions/${encodeURIComponent(sessionId)}/text_turn`, { text: item.text, event_id: item.eventId })
      if (Number.isInteger(result.turn_idx) && Number.isInteger(result.comfort)) {
        console.log('[Patient comfort]', { turn: result.turn_idx, comfort: result.comfort })
      }
      setLines((v) => [...v, { role: 'patient', text: result.patient_text, t: '' }]); setPending(null)
      setPatientLeft(result.patient_left === true)
      log(`Patient response received in ${Math.round(performance.now() - t)} ms.`)
    } catch (e) { const msg = e instanceof Error ? e.message : 'Patient response failed.'; setError(msg); log('Patient response failed. Retry the same question.') }
    finally { lock.current = false; setBusy(false) }
  }
  const finish = () => {
    if (!sessionId || pending || lock.current) return
    resetAnswers()
    sessionStorage.setItem('medlearn-assessment-session', JSON.stringify({ sessionId, patientName: patient?.name, patientLeft, transcriptComplete: true, voiceCleanup: 'not_applicable' }))
    navigate('finish')
  }
  if (!selection || !patient) return <main className="p-8"><p>Choose a patient to begin.</p><Button to="choose">Choose patient</Button></main>
  return <main className="relative flex min-h-screen flex-col overflow-hidden">
    <MeshBackground {...MESH.practise}/>
    <header className="relative flex flex-wrap items-center justify-between gap-4 px-8 py-[18px]"><div className="flex flex-wrap items-center"><Logo inactive={busy || !!sessionId} /><span className="ml-4 text-sm text-ink-secondary">{patient.name} · {patient.sub}</span></div><div className="flex gap-2"><Button variant="secondary" to="choose" disabled={busy || !!sessionId}>Choose patient</Button><Button variant="dark" onClick={finish} disabled={!sessionId || busy || !!pending}>{patientLeft ? 'Continue to assessment' : 'End conversation'}</Button></div></header>
    <div className="relative flex flex-1 flex-wrap gap-5 px-8 pt-2 pb-7">
      <PatientFile no={patient.no} fields={patient.fields}/>
      <section className="flex min-w-0 flex-[999_1_440px] flex-col items-center justify-center gap-5 text-center">
        <h1 className="text-2xl font-light">Text conversation</h1>
        {!sessionId && <Button size="lg" onClick={() => void start()} disabled={busy}>{busy ? 'Starting…' : 'Start conversation'}</Button>}
        {sessionId && <p role="status" className="text-sm text-ink-secondary">{patientLeft ? 'The patient ended the interview.' : busy ? 'Waiting for the patient…' : 'Connected'}</p>}
        {error && <p role="alert" className="text-red-700">{error}</p>}
        {pending && !busy && <Button variant="secondary" onClick={() => void send(pending)}>Retry last question</Button>}
        <form className="flex w-full max-w-[600px] gap-2" onSubmit={(e) => { e.preventDefault(); void send() }}><input aria-label="Message to patient" className="min-w-0 flex-1 rounded-input border border-hairline-input bg-white px-3" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={4000} placeholder="Type a question" disabled={!sessionId || busy || !!pending || patientLeft}/><Button type="submit" disabled={!sessionId || busy || !!pending || !message.trim() || patientLeft}>Send</Button></form>
        <p className="text-xs text-ink-mute">Text-only trial. Speech is not enabled in this mode.</p>
        <details className="w-full max-w-[600px] rounded-card bg-white/70 p-3 text-left text-sm"><summary>Activity and errors</summary>{logs.map((line, i) => <div className="font-mono text-xs" key={i}>{line}</div>)}</details>
      </section>
      <Conversation lines={lines} patientName={patient.name}/>
    </div>
  </main>
}
