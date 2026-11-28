import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import Button from '../components/ui/Button'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import Waveform from '../components/ui/Waveform'
import Conversation from '../components/practise/Conversation'
import HelpSheet from '../components/practise/HelpSheet'
import PatientFile from '../components/practise/PatientFile'
// The one voice import: swap this line for P1's hook in web/src/voice/ when it lands.
import { useFakeRealtimeSession as useRealtimeSession } from '../components/practise/useFakeRealtimeSession'
import { KLAUS, KLAUS_LINE, klausFields } from '../mock/patient'
import type { TranscriptLine } from '../types'

// mm:ss since start()
const stamp = (ms: number) => {
  const s = Math.floor(ms / 1000)
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

// Rebuilt from web/design-ref/D-Practise.dc.html.
export default function PractiseScreen() {
  const { start, stop, pushToTalk, onEvent, audioLevel } = useRealtimeSession()
  const [lines, setLines] = useState<TranscriptLine[]>([])
  const [pc, setPc] = useState(false)
  const [fresh, setFresh] = useState<string>()
  const [listening, setListening] = useState(false)
  const [help, setHelp] = useState(false)
  const startedAt = useRef<number | null>(null)
  const holding = useRef(false) // pointer up/leave/cancel can all fire for one hold: release once
  const helpBtn = useRef<HTMLButtonElement>(null)

  useEffect(
    () =>
      onEvent((e) => {
        if (e.type === 'transcript') {
          const t = stamp(Date.now() - (startedAt.current ?? Date.now()))
          setFresh(undefined)
          setLines((ls) => [...ls, { role: e.role, text: e.text, t }])
        } else if (e.type === 'unlock' && e.fact_id === 'pc') {
          // shortcut: mock fact id 'pc' fills Symptoms; map P2's real fact ids when contracts/ lands
          setPc(true)
          setFresh('Symptoms')
        }
      }),
    [onEvent],
  )
  useEffect(() => stop, [stop])

  const press = () => {
    if (holding.current) return
    holding.current = true
    setListening(true)
    if (startedAt.current === null) {
      startedAt.current = Date.now()
      void start() // first press is the user gesture browsers need for mic and audio
    }
    pushToTalk(true)
  }
  const release = () => {
    if (!holding.current) return
    holding.current = false
    setListening(false)
    pushToTalk(false)
  }
  const isTalkKey = (e: KeyboardEvent) => e.key === ' ' || e.key === 'Enter'

  const last = lines[lines.length - 1]
  const speaking = audioLevel > 0 && !listening
  const caption = listening
    ? 'Listening…'
    : !last
      ? 'Say hello to start.'
      : last.role === 'patient'
        ? `“${last.text}”`
        : `${KLAUS.name} is thinking…`

  const closeHelp = () => {
    setHelp(false)
    helpBtn.current?.focus()
  }

  return (
    <main className="relative flex min-h-screen flex-col overflow-hidden">
      <MeshBackground {...MESH.practise} />
      <header className="relative flex items-center justify-between gap-4 px-8 py-[18px]">
        <div className="flex items-baseline gap-4">
          <span className="text-xl font-medium tracking-[-0.4px]">Revelios</span>
          <span className="text-sm text-ink-secondary">{KLAUS_LINE}</span>
        </div>
        <div className="flex gap-2">
          <button
            ref={helpBtn}
            type="button"
            aria-haspopup="dialog"
            onClick={() => setHelp(true)}
            className="glass min-h-11 cursor-pointer rounded-full px-[18px] text-[15px] font-normal text-ink transition-transform duration-150 active:scale-[.97]"
          >
            Help
          </button>
          <Button variant="dark" to="finish">
            Diagnose &amp; finish
          </Button>
        </div>
      </header>
      <div className="relative flex flex-1 flex-wrap gap-5 px-8 pt-2 pb-7">
        <PatientFile no={KLAUS.no} fields={klausFields(pc)} fresh={fresh} />
        <section className="flex min-w-0 flex-[999_1_440px] flex-col items-center justify-center gap-7 text-center">
          <div
            role="img"
            aria-label="3D patient avatar placeholder"
            className={`flex size-[230px] items-center justify-center rounded-full border border-white/90 bg-[linear-gradient(135deg,#ffffff,#e9e6ff)] ${
              speaking || listening ? 'animate-talk-ring' : ''
            }`}
          >
            <svg width="96" height="96" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="#64748d" strokeWidth="1.2" strokeLinecap="round">
              <circle cx="12" cy="8" r="4" />
              <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" />
            </svg>
          </div>
          {speaking && <Waveform level={audioLevel} />}
          <p aria-live="polite" className="glass m-0 max-w-[600px] rounded-panel px-6 py-4 text-2xl leading-[1.35] tracking-[-0.24px] [--glass-alpha:.74]">
            {caption}
          </p>
          <div className="flex flex-col items-center gap-2.5">
            <Button
              size="talk"
              aria-pressed={listening}
              className={`touch-none select-none ${listening ? 'bg-primary-press!' : ''}`}
              onPointerDown={press}
              onPointerUp={release}
              onPointerLeave={release}
              onPointerCancel={release}
              onContextMenu={(e) => e.preventDefault()}
              onKeyDown={(e) => {
                if (!isTalkKey(e)) return
                e.preventDefault()
                if (!e.repeat) press()
              }}
              onKeyUp={(e) => isTalkKey(e) && release()}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                <rect x="9" y="3" width="6" height="11" rx="3" />
                <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
              </svg>
              {listening ? 'Listening — release to send' : 'Hold to talk'}
            </Button>
          </div>
        </section>
        <Conversation lines={lines} patientName={KLAUS.name} />
      </div>
      {help && <HelpSheet onClose={closeHelp} />}
    </main>
  )
}
