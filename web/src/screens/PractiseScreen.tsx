import { useEffect, useRef, useState } from 'react'
import { Avatar, getPersona, moodFromComfort } from '../avatar'
import { DEV_NAV, navigate } from '../app/router'
import { selectedPatient, readSelection } from '../api/patients'
import ConversationPanel from '../components/practise/ConversationPanel'
import { toText, type SavedSession } from '../components/practise/savedSession'
import SavedSessionModal from '../components/practise/SavedSessionModal'
import { resetAnswers } from '../components/feedback/answers'
import Button from '../components/ui/Button'
import HoldToConfirm from '../components/ui/HoldToConfirm'
import Logo from '../components/ui/Logo'
import PatientSheet from '../components/ui/PatientSheet'
import StaticBackground from '../components/ui/StaticBackground'
import Stepper from '../components/ui/Stepper'
import TactileButton from '../components/ui/TactileButton'
import type { TranscriptLine } from '../types'

// Hidden pitch demo: Robert Hayes (patient_04, 17) shows a bruise on his left cheekbone (football fall) ONLY
// when the app is opened with ?demo=bruise (e.g. http://localhost:5173/?demo=bruise#choose). Normal runs and
// the eval never see it. The story is in the pitch script; P2 facts explain it when asked.
const BRUISED_PATIENT = new URLSearchParams(window.location.search).get('demo') === 'bruise' ? 'patient_04' : null

// The voice client's own twenty-minute cutoff submits an empty diagnosis and never opens Finish, so End is
// pressed before it. Seconds since the call connected.
const END_AT = 20 * 60 - 10
const WARN_AT = END_AT - 30

const CALM_ERROR = 'Voice isn’t available right now. Please try again.'
const clockText = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
const ROUND = 'flex size-[52px] cursor-pointer items-center justify-center rounded-full disabled:cursor-not-allowed disabled:opacity-50'
const SMALL = 'min-h-11 flex-1 cursor-pointer rounded-full border bg-white px-3 text-sm disabled:cursor-not-allowed disabled:opacity-50'

// Reuse the existing voice client inside a same-origin frame. Its established lifecycle,
// transcript outbox, recovery and session cleanup remain the source of truth.
export default function PractiseScreen() {
  const [selection] = useState(readSelection)
  const patient = selectedPatient(selection)
  const frame = useRef<HTMLIFrameElement>(null)
  const observer = useRef<MutationObserver | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)
  const [status, setStatus] = useState('')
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
  const [speaking, setSpeaking] = useState(false)
  // The running call, in a ref because sync() runs outside React: connected and ended times in ms, 0 = not yet.
  const call = useRef({ started: false, from: 0, to: 0 })
  const [connectedAt, setConnectedAt] = useState(0)
  const [seconds, setSeconds] = useState(0)
  const [failed, setFailed] = useState(false)
  // A conversation loaded from a .txt file. Shown only: it never reaches the voice client or the assessment.
  const [opened, setOpened] = useState<SavedSession | null>(null)
  const [choosing, setChoosing] = useState(false)

  const doc = () => frame.current?.contentDocument
  const button = (id: string) => doc()?.getElementById(id) as HTMLButtonElement | null
  const trackCall = (idle: boolean, active: boolean, connected: boolean) => {
    const c = call.current
    if (active && !c.started) {
      call.current = { started: true, from: 0, to: 0 }
      setConnectedAt(0); setSeconds(0); setFailed(false); setComfort(null)
    }
    if (connected && !call.current.from) {
      call.current.from = Date.now()
      setConnectedAt(call.current.from)
    }
    if (c.started && !active && !c.to) c.to = Date.now()
    // Back to idle without medlearn:assessment-ready: the call could not start, or it dropped.
    if (c.started && idle) {
      c.started = false
      setConnectedAt(0); setFailed(true)
    }
  }
  const sync = () => {
    const d = doc()
    if (!d) return
    setStatus(d.getElementById('status')?.textContent || '')
    const audio = d.getElementById('audio') as HTMLAudioElement | null
    // duck-typed: the stream comes from the frame's window, so instanceof MediaStream is false here
    const src = audio?.srcObject as MediaStream | null | undefined
    const remote = src && typeof src.getAudioTracks === 'function' ? src : null
    setVoiceStream((prev) => (prev === remote ? prev : remote))
    const enabled = (id: string) => button(id)?.disabled === false
    setCanStart(enabled('connect'))
    setCanEnd(enabled('end'))
    setCanSend(enabled('send'))
    setCanRetry(enabled('retry-end'))
    setCanContinue(enabled('continue-assessment'))
    setCanDownload(enabled('download'))
    trackCall(enabled('connect'), enabled('end'), enabled('send'))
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
      setLoadFailed(true)
      return
    }
    setLoadFailed(false)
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
      const { from, to } = call.current
      const durationSec = from ? Math.round(((to || Date.now()) - from) / 1000) : undefined
      sessionStorage.setItem('medlearn-assessment-session', JSON.stringify({ ...detail, patientName: patient?.name, durationSec }))
      observer.current?.disconnect()
      navigate('finish')
    }, { once: true })
    ;(d.getElementById('student-id') as HTMLInputElement).value = selection.studentId
    ;(d.getElementById('access-token') as HTMLInputElement).value = selection.accessToken
    const picker = d.getElementById('persona') as HTMLSelectElement
    if (patient && !Array.from(picker.options).some((option) => option.value === selection.persona)) {
      picker.add(new Option(patient.name, selection.persona))
    }
    picker.value = selection.persona
    observer.current = new MutationObserver(sync)
    observer.current.observe(d.body, { childList: true, subtree: true, attributes: true, characterData: true })
    setLoaded(true)
    sync()
  }
  useEffect(() => () => observer.current?.disconnect(), [])

  useEffect(() => {
    if (!connectedAt) return
    const tick = () => {
      const { from, to } = call.current
      const s = Math.floor(((to || Date.now()) - from) / 1000)
      setSeconds(s)
      if (s >= END_AT && !to) button('end')?.click()
    }
    const timer = setInterval(tick, 1000)
    return () => clearInterval(timer)
  }, [connectedAt])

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
  const firstName = patient.name.split(' ')[0]
  const error = loadFailed || failed || (canRetry && !canEnd)

  const download = () => {
    const url = URL.createObjectURL(new Blob([toText({ patientName: patient.name, lines: messages })], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `revelios-${patient.name.toLowerCase().replace(/\s+/g, '-')}-${new Date().toISOString().slice(0, 10)}.txt`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  const statusText = error ? CALM_ERROR
    : !loaded ? 'Preparing…'
    : canStart ? 'Hold the button to start the conversation.'
    : !canEnd ? 'Ending the conversation…'
    : status.startsWith('The patient is ending') ? `${firstName} is ending the conversation…`
    : !canSend ? 'Connecting…'
    : seconds >= WARN_AT ? '30 seconds left. The conversation will end on its own.'
    : muted ? 'Microphone muted'
    : speaking ? `${firstName} is speaking…`
    : `${firstName} is listening…`

  return (
    <main className="relative min-h-screen overflow-hidden bg-white">
      <StaticBackground height={820} />
      <ExamRoom />
      <header className="relative mx-auto box-border flex max-w-[1360px] flex-wrap items-center justify-between gap-6 px-6 py-[18px]">
        <Logo inactive={busy} />
        <Stepper active={1} className="min-w-0 flex-[0_1_520px]" />
        <span aria-hidden="true" className="hidden w-[120px] lg:block" />
      </header>

      {/* DOM order is the phone order: avatar and controls, conversation, file. */}
      <div className="relative mx-auto box-border grid max-w-[1360px] grid-cols-[minmax(0,1fr)] items-start gap-6 px-6 pt-2 pb-14 lg:grid-cols-[minmax(300px,1fr)_minmax(0,1.5fr)] xl:grid-cols-[minmax(0,1fr)_minmax(0,1.75fr)_minmax(0,1fr)]">
        <section aria-label="Patient" className="flex min-w-0 flex-col items-center gap-3.5 text-center lg:order-2">
          <div role="img" aria-label={`${patient.name}, 3D patient avatar`} className="relative h-[46vh] max-h-[532px] min-h-60 w-full max-w-[560px] lg:h-[54vh]">
            {/* 3D patient (web/src/avatar, owner p5-avatar). Sex comes from the persona
                (avatar/personas.ts: Sarah = woman, the others men) until P2's case carries it. */}
            <Avatar className="absolute inset-0" patient={{ age: patient.age ?? null, sex: patient.presentation }} persona={patient.id} stream={voiceStream} bruise={patient.id === BRUISED_PATIENT}
              mood={face?.mood ?? null} moodIntensity={face?.intensity ?? null} onSpeakingChange={setSpeaking} />
          </div>
          <p role="status" className={`m-0 text-[15px] ${error ? 'text-[#9a3412]' : 'text-ink-secondary'}`}>{statusText}</p>
          {transcriptionNotice && <div role="status" className="max-w-[560px] rounded-card bg-amber-50 px-4 py-3 text-sm text-amber-900"><p className="m-0">{transcriptionNotice}</p><button type="button" className="mt-2 min-h-11 cursor-pointer underline" onClick={() => { const notice = doc()?.getElementById('transcription-notice'); if (notice) notice.hidden = true; setTranscriptionNotice('') }}>Dismiss message</button></div>}
          <div className="flex flex-wrap items-start justify-center gap-3">
            <HoldToConfirm filled={busy} disabled={!loaded || !canStart} onConfirm={() => { setOpened(null); button('connect')?.click() }}>
              <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d={MIC} /></svg>
              {!busy ? 'Hold to start the conversation' : canSend ? 'Conversation running' : canEnd ? 'Connecting…' : 'Conversation ended'}
            </HoldToConfirm>
            <TactileButton variant="dark" className="min-h-[58px]! px-[26px]! text-lg! [--lip:#0d0f33]" onClick={() => button('end')?.click()} disabled={!canEnd}>End conversation</TactileButton>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3">
            <button type="button" aria-pressed={muted} aria-label="Mute microphone" title={muted ? 'Unmute microphone' : 'Mute microphone'} disabled={!canSend} onClick={() => button('mic')?.click()}
              className={`${ROUND} ${muted ? 'border-0 bg-[#9a3412] text-white' : 'border border-hairline bg-white text-primary'}`}>
              <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d={MIC} />{muted && <path d="M4 4l16 16" />}</svg>
            </button>
            {canRetry && <button type="button" aria-label="Retry ending the conversation" title="Retry" onClick={() => button('retry-end')?.click()} className={`${ROUND} border border-hairline bg-white text-ink-secondary`}>
              <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5" /></svg>
            </button>}
            {canContinue && <Button variant="secondary" onClick={() => button('continue-assessment')?.click()}>Continue to assessment</Button>}
          </div>
          <p className="m-0 text-xs text-ink-secondary">Voice sessions have a twenty-minute limit. Transcripts are saved locally; audio is not recorded.</p>
        </section>

        <ConversationPanel className="lg:order-1" lines={opened?.lines ?? messages} patientName={opened?.patientName ?? patient.name} clock={clockText(seconds)} onBack={opened ? () => setOpened(null) : undefined}>
          <form className="flex gap-2 border-t border-hairline pt-3" onSubmit={(e) => { e.preventDefault(); send() }}>
            <input aria-label="Type a question" className="box-border min-h-11 min-w-0 flex-1 rounded-full border border-hairline-input bg-white px-3.5 text-[15px]" value={text} onChange={(e) => setText(e.target.value)} placeholder="Or type a question" maxLength={4000} disabled={!canSend} />
            <Button type="submit" disabled={!canSend || !text.trim()}>Send</Button>
          </form>
          <div className="flex gap-2">
            <button type="button" className={`${SMALL} border-hairline text-ink-secondary`} disabled={!messages.some((m) => m.t !== 'live')} onClick={download}>Download (.txt)</button>
            <button type="button" className={`${SMALL} border-primary text-primary`} disabled={busy} onClick={() => setChoosing(true)}>Find saved sessions</button>
          </div>
        </ConversationPanel>

        <section aria-label="Patient file" className="flex min-w-0 flex-col gap-3 pt-3 lg:order-3 lg:col-span-2 xl:col-span-1">
          <PatientSheet fields={patient.fields} size="lg" photo={patient.photo} />
          <button type="button" disabled={busy} onClick={() => navigate('choose')} className="min-h-11 cursor-pointer self-end rounded-full border border-hairline bg-white/80 px-[18px] text-[15px] text-ink-secondary disabled:cursor-not-allowed disabled:opacity-50">
            <span aria-hidden="true">←</span> Choose another patient
          </button>
        </section>

        {DEV_NAV && <section aria-label="Developer tools" className="col-span-full flex flex-col gap-2 rounded-card bg-white/70 p-3 text-sm lg:order-4">
          <p className="m-0">{status}</p>
          {latestError && <p className="m-0 text-red-700">{latestError}</p>}
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" onClick={() => button('find-sessions')?.click()} disabled={busy}>Find sessions on server</Button>
            <select aria-label="Saved sessions" className="min-w-0 flex-1 rounded-input border border-hairline-input bg-white p-2" value={savedSession} disabled={busy || !savedSessions.length} onChange={(e) => { const d = doc(); const select = d?.getElementById('saved-sessions') as HTMLSelectElement | null; if (!d || !select) return; select.value = e.target.value; const event = d.createEvent('Event'); event.initEvent('change', true, false); select.dispatchEvent(event); sync() }}>
              <option value="">Select a saved session</option>{savedSessions.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
            <Button variant="secondary" onClick={() => button('download')?.click()} disabled={!canDownload}>Download JSON</Button>
          </div>
          <details><summary className="cursor-pointer">Activity and errors</summary><div className="mt-2 max-h-40 overflow-auto font-mono text-xs">{logs.map((line, i) => <div key={i}>{line}</div>)}</div><button className="mt-2 underline" type="button" onClick={() => button('recover')?.click()}>Retry unsaved transcripts</button></details>
        </section>}
      </div>

      <SavedSessionModal open={choosing} onClose={() => setChoosing(false)} onOpen={(session) => { setOpened(session); setChoosing(false) }} />
      <iframe ref={frame} title="Voice connection" src="/api/voice/demo" allow="microphone; autoplay" onLoad={attach} style={{ position: 'fixed', width: 1, height: 1, opacity: 0, pointerEvents: 'none', border: 0 }} tabIndex={-1} aria-hidden="true" />
    </main>
  )
}

const MIC = 'M9 3h6v11a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3'

// Exam-room line art behind the avatar, from D2-Practise.
function ExamRoom() {
  return (
    <svg aria-hidden="true" viewBox="0 0 700 560" className="absolute top-[110px] left-1/2 hidden h-[560px] w-[700px] -translate-x-1/2 opacity-70 xl:block" fill="none" stroke="#8fa9c4" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M30 20h640" />
      <path d="M50 24c-6 70 10 140 0 210s10 140 0 210M78 24c-6 70 10 140 0 210s10 140 0 210M106 24c-6 70 10 140 0 210s10 140 0 210" stroke="#b9b9f9" strokeWidth="9" opacity=".7" />
      <rect x="540" y="70" width="120" height="150" rx="6" /><path d="M558 100h84M558 125h60M558 150h74M558 175h40" strokeWidth="1.3" />
      <path d="M400 470h260M400 470v-34h260v34M420 470v80M640 470v80M400 436c16-24 50-24 66 0" />
      <path d="M0 552h700" strokeWidth="1" />
    </svg>
  )
}
