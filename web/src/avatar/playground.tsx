// Dev-only playground for the avatar. Simulates P1 (patient audio stream + audioLevel) and
// P2 (mood tags) so the avatar can be tested before their parts are wired into the UI.

import { StrictMode, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import '../index.css'
import { AVATAR_MOODS, Avatar, toAvatarMood, type AvatarStatus } from './index'
import { PERSONAS } from './personas'
import { ageBand } from './models'

type Source = 'none' | 'file' | 'mic'

function Playground() {
  const [persona, setPersona] = useState('anxious_talker')
  const [sex, setSex] = useState('F')
  const [age, setAge] = useState(56)
  const [mode, setMode] = useState<'auto' | '2d'>('auto')
  const [mood, setMood] = useState('')
  const [intensity, setIntensity] = useState(0.6)
  const [level, setLevel] = useState(0)
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [source, setSource] = useState<Source>('none')
  const [status, setStatus] = useState<AvatarStatus>('loading')
  const [fps, setFps] = useState(0)
  const [speaking, setSpeaking] = useState(false)
  const [loadMs, setLoadMs] = useState<number | null>(null)
  const loadStart = useRef(performance.now())
  function onStatus(st: AvatarStatus) {
    setStatus(st)
    if (st === 'loading') loadStart.current = performance.now()
    if (st === '3d') setLoadMs(Math.round(performance.now() - loadStart.current))
  }
  const cleanup = useRef<() => void>(() => undefined)

  // Measures the page frame rate, to check that the 3D face doesn't make the laptop struggle.
  useEffect(() => {
    let frames = 0
    let raf = 0
    const loop = () => {
      frames++
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    const t = setInterval(() => {
      setFps(frames)
      frames = 0
    }, 1000)
    return () => {
      cancelAnimationFrame(raf)
      clearInterval(t)
    }
  }, [])

  function stopSource() {
    cleanup.current()
    cleanup.current = () => undefined
    setStream(null)
    setSource('none')
    setLevel(0)
  }

  // Measures loudness (like P1's audioLevel) from any MediaStream.
  function meter(ctx: AudioContext, s: MediaStream): () => void {
    const analyser = ctx.createAnalyser()
    analyser.fftSize = 512
    ctx.createMediaStreamSource(s).connect(analyser)
    const buf = new Float32Array(analyser.fftSize)
    let raf = 0
    const tick = () => {
      analyser.getFloatTimeDomainData(buf)
      let sum = 0
      for (const x of buf) sum += x * x
      setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 6))
      raf = requestAnimationFrame(tick)
    }
    tick()
    return () => cancelAnimationFrame(raf)
  }

  // An audio file becomes a MediaStream, the same shape P1 gets from WebRTC, and is played aloud.
  async function useFile(file: File) {
    stopSource()
    const ctx = new AudioContext()
    const buffer = await ctx.decodeAudioData(await file.arrayBuffer())
    const src = ctx.createBufferSource()
    src.buffer = buffer
    const dest = ctx.createMediaStreamDestination()
    src.connect(dest)
    src.connect(ctx.destination)
    const stopMeter = meter(ctx, dest.stream)
    src.start()
    src.onended = () => stopSource()
    cleanup.current = () => {
      stopMeter()
      src.onended = null
      try {
        src.stop()
      } catch {
        /* already stopped */
      }
      void ctx.close()
    }
    setStream(dest.stream)
    setSource('file')
  }

  async function useMic() {
    stopSource()
    const mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true } })
    const ctx = new AudioContext()
    const stopMeter = meter(ctx, mic)
    cleanup.current = () => {
      stopMeter()
      mic.getTracks().forEach((t) => t.stop())
      void ctx.close()
    }
    setStream(mic)
    setSource('mic')
  }

  const btn = 'rounded border border-slate-300 bg-white px-2 py-1 text-sm hover:bg-slate-100'
  return (
    <main className="grid min-h-screen grid-cols-[1fr_340px] bg-slate-50">
      <section className="relative h-screen">
        <Avatar patient={{ sex, age }} persona={persona} mood={mood} moodIntensity={intensity} stream={stream} audioLevel={level} mode={mode} onStatus={onStatus} onSpeakingChange={setSpeaking} />
      </section>
      <aside className="space-y-4 overflow-y-auto border-l border-slate-200 bg-white p-4 text-sm">
        <h1 className="text-lg font-semibold">Avatar playground</h1>
        <p>
          Status: <b>{status}</b>{loadMs !== null && <> (loaded in {loadMs} ms)</>} · {fps} fps · speaking: <b>{String(speaking)}</b> · mood shown: <b>{toAvatarMood(mood, PERSONAS[persona].restingMood)}</b>
        </p>
        <div className="grid grid-cols-2 gap-2">
          <label className="block">
            Sex (case)
            <select className="mt-1 block w-full rounded border p-1" value={sex} onChange={(e) => setSex(e.target.value)}>
              <option value="F">female</option>
              <option value="M">male</option>
            </select>
          </label>
          <label className="block">
            Age: {age} ({ageBand(age)})
            <input type="range" min={3} max={90} value={age} onChange={(e) => setAge(Number(e.target.value))} className="mt-2 block w-full" />
          </label>
        </div>
        <label className="block">
          Persona (P2 id)
          <select className="mt-1 block w-full rounded border p-1" value={persona} onChange={(e) => setPersona(e.target.value)}>
            {Object.keys(PERSONAS).map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </label>
        <label className="block">
          Mode
          <select className="mt-1 block w-full rounded border p-1" value={mode} onChange={(e) => setMode(e.target.value as 'auto' | '2d')}>
            <option value="auto">auto (3D; 2D only if 3D can't run)</option>
            <option value="2d">2d only</option>
          </select>
        </label>
        <div>
          Mood tag (as P2 would send)
          <input className="mt-1 block w-full rounded border p-1" placeholder="e.g. worried, joking, embarrassed" value={mood} onChange={(e) => setMood(e.target.value)} />
          <div className="mt-2 flex flex-wrap gap-1">
            {AVATAR_MOODS.map((m) => (
              <button key={m} className={btn} onClick={() => setMood(m)}>
                {m}
              </button>
            ))}
            <button className={btn} onClick={() => setMood('')}>
              clear
            </button>
          </div>
        </div>
        <label className="block">
          Intensity: {intensity.toFixed(2)} (0.3 ≈ a cold, 0.9 ≈ a cancer result)
          <input type="range" min={0} max={1} step={0.05} value={intensity} onChange={(e) => setIntensity(Number(e.target.value))} className="block w-full" />
        </label>
        <div>
          Patient voice (as P1 would pass it)
          <div className="mt-1 flex flex-wrap gap-1">
            <label className={btn}>
              Audio file…
              <input type="file" accept="audio/*" className="hidden" onChange={(e) => e.target.files?.[0] && void useFile(e.target.files[0])} />
            </label>
            <button className={btn} onClick={() => void useMic()}>
              Microphone
            </button>
            <button className={btn} onClick={stopSource}>
              Stop
            </button>
          </div>
          <p className="mt-1 text-slate-500">Source: {source}. With a source, the mouth follows real speech sounds.</p>
        </div>
        <label className="block">
          audioLevel without a stream: {level.toFixed(2)}
          <input type="range" min={0} max={1} step={0.01} value={level} disabled={source !== 'none'} onChange={(e) => setLevel(Number(e.target.value))} className="block w-full" />
        </label>
      </aside>
    </main>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Playground />
  </StrictMode>,
)
