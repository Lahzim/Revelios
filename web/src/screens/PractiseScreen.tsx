import { useEffect, useRef, useState } from 'react'
import { Avatar, getPersona, moodFromComfort } from '../avatar'
import { navigate } from '../app/router'
import { PATIENTS, readSelection } from '../api/patients'
import Conversation from '../components/practise/Conversation'
import { resetAnswers } from '../components/feedback/answers'
import PatientFile from '../components/practise/PatientFile'
import Button from '../components/ui/Button'
import Logo from '../components/ui/Logo'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import type { TranscriptLine } from '../types'

// Hidden pitch demo: Robert Hayes (patient_04, 17) shows a bruise on his left cheekbone (football fall) ONLY
// when the app is opened with ?demo=bruise (e.g. http://localhost:5173/?demo=bruise#choose). Normal runs and
// the eval never see it. The story is in the pitch script; P2 facts explain it when asked.
const BRUISED_PATIENT = new URLSearchParams(window.location.search).get('demo') === 'bruise' ? 'patient_04' : null

// Reuse the existing voice client inside a same-origin frame. Its established lifecycle,
// transcript outbox, recovery and session cleanup remain the source of truth.
export default function PractiseScreen() {
  const [selection] = useState(readSelection)
  const patient = PATIENTS.find((p) => p.id === selection?.persona)
  const frame = useRef<HTMLIFrameElement>(null)
  const observer = useRef<MutationObserver | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [status, setStatus] = useState('Preparing voice client…')
  const [messages, setMessages] = useState<TranscriptLine[]>([])
  const [logs, setLogs] = useState<string[]>([])
  const [latestError, setLatestError] = useState('')
  const [transcriptionNotice, setTranscriptionNotice] = useState('')
  const [text, setText] = useState('')
  const [canStart, setCanStart] = useState(false)
  const [canEnd, setCanEnd] = useState(false)
  const [canSend, setCanSend] = useState(false)
  const [canRetry, setCanRetry] = useState(false)
  const [canContinue, setCanContinue] = useState(false)
  const [canDownload, setCanDownload] = useState(false)
  const [muted, setMuted] = useState(false)
  const [savedSessions, setSavedSessions] = useState<{ id: string; label: string }[]>([])
  const [savedSession, setSavedSession] = useState('')
  // The patient's voice stream from the voice client's <audio>; the avatar only listens (lip sync).
  const [voiceStream, setVoiceStream] = useState<MediaStream | null>(null)
  // Patient comfort (1..10) from the voice client after each student turn; drives the avatar's face.
  const [comfort, setComfort] = useState<number | null>(null)

  const doc = () => frame.current?.contentDocument
  const button = (id: string) => doc()?.getElementById(id) as HTMLButtonElement | null
  const sync = () => {
    const d = doc()
    if (!d) return
    setStatus(d.getElementById('status')?.textContent || 'Voice client unavailable')
    const audio = d.getElementById('audio') as HTMLAudioElement | null
    // duck-typed: the stream comes from the frame's window, so instanceof MediaStream is false here
    const src = audio?.srcObject as MediaStream | null | undefined
    const remote = src && typeof src.getAudioTracks === 'function' ? src : null
    setVoiceStream((prev) => (prev === remote ? prev : remote))
    setCanStart(!button('connect')?.disabled)
    setCanEnd(!button('end')?.disabled)
    setCanSend(!button('send')?.disabled)
    setCanRetry(!button('retry-end')?.disabled)
    setCanContinue(!button('continue-assessment')?.disabled)
    setCanDownload(!button('download')?.disabled)
    setMuted(button('mic')?.textContent === 'Unmute microphone')
    const saved = d.getElementById('saved-sessions') as HTMLSelectElement | null
    setSavedSessions(saved ? Array.from(saved.options).filter((o) => o.value).map((o) => ({ id: o.value, label: o.textContent || o.value })) : [])
    setSavedSession(saved?.value || '')
    setLogs(Array.from(d.querySelectorAll('#log > div'), (node) => node.textContent || '').slice(0, 30))
    setLatestError(d.querySelector('#log > div.error')?.textContent || '')
    const notice = d.getElementById('transcription-notice')
    setTranscriptionNotice(notice && !notice.hidden ? notice.textContent || '' : '')
    setMessages(Array.from(d.querySelectorAll('#conversation > div'), (node) => {
      const value = node.textContent || ''
      const cut = value.indexOf(': ')
      const who = cut < 0 ? '' : value.slice(0, cut)
      return { role: who.startsWith('Student') ? 'student' : 'patient', text: cut < 0 ? value : value.slice(cut + 2), t: (node as HTMLElement).dataset.live === 'true' ? 'live' : who.includes('partial transcript') ? 'partial transcript' : who.startsWith('Patient') ? 'unverified' : who.includes('unmatched') ? 'unmatched' : '' }
    }))
  }
  const attach = () => {
    observer.current?.disconnect()
    const d = doc()
    if (!d || !selection || !d.getElementById('connect')) {
      setStatus('Voice client could not load. Check that the backend is running.')
      return
    }
    d.body.dataset.assessmentFlow = 'true'
    d.addEventListener('medlearn:patient-comfort', (event) => {
      const detail = (event as CustomEvent<{ turn: number; comfort: number }>).detail
      console.log('[Patient comfort]', detail)
      if (Number.isFinite(detail?.comfort)) setComfort(detail.comfort)
    })
    d.addEventListener('medlearn:assessment-ready', (event) => {
      const detail = (event as CustomEvent<{ sessionId: string; transcriptComplete: boolean | null; voiceCleanup: string; patientLeft?: boolean }>).detail
      if (!detail?.sessionId) return
      resetAnswers()
      sessionStorage.setItem('medlearn-assessment-session', JSON.stringify({ ...detail, patientName: patient?.name }))
      observer.current?.disconnect()
      navigate('finish')
    }, { once: true })
    ;(d.getElementById('student-id') as HTMLInputElement).value = selection.studentId
    ;(d.getElementById('access-token') as HTMLInputElement).value = selection.accessToken
    ;(d.getElementById('persona') as HTMLSelectElement).value = selection.persona
    observer.current = new MutationObserver(sync)
    observer.current.observe(d.body, { childList: true, subtree: true, attributes: true, characterData: true })
    setLoaded(true)
    sync()
  }
  useEffect(() => () => observer.current?.disconnect(), [])

  const send = () => {
    const d = doc()
    if (!d || !text.trim() || !canSend) return
    ;(d.getElementById('message') as HTMLInputElement).value = text
    const event = d.createEvent('Event')
    event.initEvent('submit', true, true)
    d.getElementById('form')?.dispatchEvent(event)
    setText('')
  }

  if (!selection || !patient) return <main className="p-8"><p>Choose a patient to begin.</p><Button to="choose">Choose patient</Button></main>
  const persona = getPersona(patient.id)
  const face = moodFromComfort(comfort, persona.distress, persona.restingMood)
  const busy = loaded && !canStart
  const last = messages[messages.length - 1]
  return (
    <main className="relative flex min-h-screen flex-col overflow-hidden">
      <MeshBackground {...MESH.practise} />
      <header className="relative flex flex-wrap items-center justify-between gap-4 px-8 py-[18px]">
        <div className="flex flex-wrap items-center"><Logo inactive={busy} /><span className="ml-4 text-sm text-ink-secondary">{patient.name} · {patient.sub}</span></div>
        <div className="flex gap-2"><Button variant="secondary" onClick={() => navigate('choose')} disabled={busy}>Choose patient</Button><Button variant="dark" onClick={() => button('end')?.click()} disabled={!canEnd}>End conversation</Button></div>
      </header>
      <div className="relative flex flex-1 flex-wrap gap-5 px-8 pt-2 pb-7">
        <PatientFile no={patient.no} fields={patient.fields} />
        <section className="flex min-w-0 flex-[999_1_440px] flex-col items-center justify-center gap-5 text-center">
          <div className="relative size-[200px] overflow-hidden rounded-full border border-white/90 bg-[linear-gradient(135deg,#ffffff,#e9e6ff)]">
            {/* 3D patient (web/src/avatar, owner p5-avatar). Age from the patient list; sex from the persona
                (avatar/personas.ts: Sarah = woman, the others men) until P2's case carries it. */}
            <Avatar className="absolute inset-0" patient={{ age: Number(patient.sub) || null }} persona={patient.id} stream={voiceStream} bruise={patient.id === BRUISED_PATIENT}
              mood={face?.mood ?? null} moodIntensity={face?.intensity ?? null} />
          </div>
          {last && <p aria-live="polite" className="glass m-0 max-w-[600px] rounded-panel px-6 py-4 text-xl">{`${last.role === 'patient' ? patient.name : 'You'}: ${last.text}`}</p>}
          <p role="status" className="m-0 text-sm text-ink-secondary">{status}</p>
          {latestError && <p role="alert" className="m-0 text-sm text-red-700">{latestError}</p>}
          {transcriptionNotice && <div role="status" className="max-w-[600px] rounded-card bg-amber-50 px-4 py-3 text-sm text-amber-900"><p className="m-0">{transcriptionNotice}</p><button type="button" className="mt-2 cursor-pointer underline" onClick={() => { const notice = doc()?.getElementById('transcription-notice'); if (notice) notice.hidden = true; setTranscriptionNotice('') }}>Dismiss message</button></div>}
          <div className="flex flex-wrap justify-center gap-2">
            <Button size="lg" onClick={() => button('connect')?.click()} disabled={!loaded || !canStart}>Start conversation</Button>
            <Button variant="secondary" onClick={() => button('mic')?.click()} disabled={!canSend}>{muted ? 'Unmute microphone' : 'Mute microphone'}</Button>
            <Button variant="secondary" onClick={() => button('retry-end')?.click()} disabled={!canRetry}>Retry session end</Button>
            {canContinue && <Button variant="secondary" onClick={() => button('continue-assessment')?.click()}>Continue to assessment</Button>}
            <Button variant="secondary" onClick={() => button('download')?.click()} disabled={!canDownload}>Download conversation</Button>
          </div>
          <form className="flex w-full max-w-[600px] gap-2" onSubmit={(e) => { e.preventDefault(); send() }}>
            <input aria-label="Message to patient" className="min-w-0 flex-1 rounded-input border border-hairline-input bg-white px-3" value={text} onChange={(e) => setText(e.target.value)} placeholder="Or type a question" maxLength={4000} disabled={!canSend} />
            <Button type="submit" disabled={!canSend || !text.trim()}>Send</Button>
          </form>
          <div className="flex w-full max-w-[600px] flex-wrap items-center justify-center gap-2">
            <Button variant="secondary" onClick={() => button('find-sessions')?.click()} disabled={busy}>Find saved sessions</Button>
            <select aria-label="Saved sessions" className="min-w-0 flex-1 rounded-input border border-hairline-input bg-white p-2" value={savedSession} disabled={busy || !savedSessions.length} onChange={(e) => { const d = doc(); const select = d?.getElementById('saved-sessions') as HTMLSelectElement | null; if (!d || !select) return; select.value = e.target.value; const event = d.createEvent('Event'); event.initEvent('change', true, false); select.dispatchEvent(event); sync() }}>
              <option value="">Select a saved session</option>{savedSessions.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
          </div>
          <p className="m-0 text-xs text-ink-mute">Voice sessions have a five-minute limit. Transcripts are saved locally; audio is not recorded.</p>
          <details className="w-full max-w-[600px] rounded-card bg-white/70 p-3 text-left text-sm"><summary className="cursor-pointer">Activity and errors</summary><div className="mt-2 max-h-40 overflow-auto font-mono text-xs">{logs.map((line, i) => <div key={i}>{line}</div>)}</div><button className="mt-2 underline" type="button" onClick={() => button('recover')?.click()}>Retry unsaved transcripts</button></details>
        </section>
        <Conversation lines={messages} patientName={patient.name} />
      </div>
      <iframe ref={frame} title="Voice connection" src="/api/voice/demo" allow="microphone; autoplay" onLoad={attach} style={{ position: 'fixed', width: 1, height: 1, opacity: 0, pointerEvents: 'none', border: 0 }} tabIndex={-1} aria-hidden="true" />
    </main>
  )
}
