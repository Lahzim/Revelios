// Dev-only scripted demo: shows the patient avatars cycling through the common patient moods and
// talking. Not part of the build. With ?offline the mouth follows the sample's loudness instead
// of a live audio stream, so the demo can be rendered frame by frame into a smooth video.

import { StrictMode, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '../index.css'
import { Avatar, type AvatarPatient } from './index'

interface Step {
  patient: AvatarPatient
  persona: string
  label: string
  mood: string
  intensity?: number
  talk?: boolean
  ms: number
}

const DAVID: AvatarPatient = { sex: 'M', age: 56 }
const ANNA: AvatarPatient = { sex: 'F', age: 42 }
const P = (sex: 'M' | 'F', age: number): AvatarPatient => ({ sex, age })
const D = 'reserved_downplayer'
const A = 'anxious_talker'
const SCRIPT: Step[] = [
  { patient: DAVID, persona: D, label: 'David, 56 · listening', mood: 'neutral', ms: 2500 },
  { patient: DAVID, persona: D, label: 'worried · "probably a cold"', mood: 'worried', intensity: 0.25, ms: 2800 },
  { patient: DAVID, persona: D, label: 'worried · "the scan shows a mass"', mood: 'worried', intensity: 0.95, ms: 2800 },
  { patient: DAVID, persona: D, label: 'anxious', mood: 'anxious', intensity: 0.7, ms: 2600 },
  { patient: DAVID, persona: D, label: 'astonished · bad news', mood: 'astonished', intensity: 0.7, ms: 2600 },
  { patient: DAVID, persona: D, label: 'sad', mood: 'sad', intensity: 0.7, ms: 2600 },
  { patient: DAVID, persona: D, label: 'happy · relieved news', mood: 'happy', intensity: 0.7, ms: 2600 },
  { patient: DAVID, persona: D, label: 'talking (worried)', mood: 'worried', intensity: 0.6, talk: true, ms: 7000 },
  { patient: ANNA, persona: A, label: 'Anna, 42 · listening', mood: 'neutral', ms: 2500 },
  { patient: ANNA, persona: A, label: 'anxious', mood: 'anxious', intensity: 0.7, ms: 2600 },
  { patient: ANNA, persona: A, label: 'sad', mood: 'sad', intensity: 0.7, ms: 2600 },
  { patient: ANNA, persona: A, label: 'embarrassed', mood: 'embarrassed', intensity: 0.7, ms: 2600 },
  { patient: ANNA, persona: A, label: 'thinking', mood: 'thinking', intensity: 0.7, ms: 2600 },
  { patient: ANNA, persona: A, label: 'tired', mood: 'tired', intensity: 0.7, ms: 2600 },
  { patient: ANNA, persona: A, label: 'happy', mood: 'happy', intensity: 0.7, ms: 2600 },
  { patient: ANNA, persona: A, label: 'talking (anxious)', mood: 'anxious', intensity: 0.6, talk: true, ms: 6000 },
  { patient: P('M', 15), persona: A, label: 'Teen boy, 15 · embarrassed', mood: 'embarrassed', ms: 2800 },
  { patient: P('F', 15), persona: A, label: 'Teen girl, 15 · sad', mood: 'sad', ms: 2800 },
  { patient: P('M', 74), persona: D, label: 'Man, 74 · tired', mood: 'tired', ms: 2800 },
  { patient: P('F', 75), persona: D, label: 'Woman, 75 · happy', mood: 'happy', ms: 2800 },
]

const OFFLINE = new URLSearchParams(location.search).has('offline')

function Demo() {
  const [i, setI] = useState(-1)
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [level, setLevel] = useState(0)
  const audio = useRef<{ ctx: AudioContext; buffer: AudioBuffer } | null>(null)
  const playing = useRef<AudioBufferSourceNode | null>(null)

  async function loadAudio(file: File) {
    const ctx = new AudioContext()
    audio.current = { ctx, buffer: await ctx.decodeAudioData(await file.arrayBuffer()) }
  }

  // Each "talk" step plays the sample as a MediaStream, the same shape P1 gets from WebRTC.
  useEffect(() => {
    const step = SCRIPT[i]
    if (!step) return
    playing.current?.stop()
    setStream(null)
    setLevel(0)
    let raf = 0
    if (step.talk && audio.current && OFFLINE) {
      // Loudness envelope of the sample at the current (possibly simulated) time.
      const data = audio.current.buffer.getChannelData(0)
      const rate = audio.current.buffer.sampleRate
      const t0 = performance.now()
      const tick = () => {
        const at = Math.floor(((performance.now() - t0) / 1000) * rate)
        let sum = 0
        const win = Math.floor(rate * 0.04)
        for (let k = at; k < Math.min(data.length, at + win); k++) sum += data[k] * data[k]
        setLevel(Math.min(1, Math.sqrt(sum / win) * 5))
        raf = requestAnimationFrame(tick)
      }
      raf = requestAnimationFrame(tick)
    } else if (step.talk && audio.current) {
      const { ctx, buffer } = audio.current
      const src = ctx.createBufferSource()
      src.buffer = buffer
      const dest = ctx.createMediaStreamDestination()
      src.connect(dest)
      src.connect(ctx.destination)
      src.start()
      playing.current = src
      setStream(dest.stream)
    }
    const t = setTimeout(() => setI((n) => (n + 1 < SCRIPT.length ? n + 1 : n)), step.ms)
    return () => {
      clearTimeout(t)
      cancelAnimationFrame(raf)
    }
  }, [i])

  const step = SCRIPT[Math.max(0, i)]
  return (
    <main className="relative h-screen w-screen bg-gradient-to-b from-slate-100 to-slate-200">
      <Avatar patient={step.patient} persona={step.persona} mood={step.mood} moodIntensity={step.intensity} stream={stream} audioLevel={level} />
      <div className="pointer-events-none absolute bottom-6 left-1/2 -translate-x-1/2 rounded-full bg-slate-900/80 px-5 py-2 text-lg font-medium text-white">
        {i < 0 ? 'Bedside · patient avatar' : step.label}
      </div>
      {i < 0 && (
        <div className="absolute left-4 top-4 flex gap-2 rounded bg-white/90 p-2 text-sm">
          <label className="cursor-pointer rounded border px-2 py-1">
            Voice sample…
            <input type="file" accept="audio/*" className="hidden" onChange={(e) => e.target.files?.[0] && void loadAudio(e.target.files[0])} />
          </label>
          <button id="start" className="rounded border bg-slate-900 px-3 py-1 text-white" onClick={() => setI(0)}>
            Start
          </button>
        </div>
      )}
    </main>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Demo />
  </StrictMode>,
)
