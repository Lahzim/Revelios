// Dev-only end-to-end demo: a real voice call with the patient, the 3D avatar, and the assessment at
// the end. It uses the same backend calls as P1's voice/demo.html (POST /sessions, /voice/realtime,
// /sessions/{id}/turn, /patient_turn, /end, GET /debrief) through Vite's /api proxy.
// Not part of the build; P4's real UI replaces it. Simplified on purpose: no offline transcript
// recovery (P1's page has that).
//
// Access: the backend's local mode rejects the Vite dev server (Origin localhost:5173 ≠ host, flag
// F25). Until that is fixed, set MEDLEARN_STUDENT_TOKENS in .env and enter the token here.
//
// Mood: P2 does not emit mood events yet. The page listens to /sessions/{id}/events (type "mood")
// and, until those arrive, reads the patient's own words (toAvatarMood). The badge says which.

import { StrictMode, useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import '../index.css'
import { Avatar, moodIntensity, toAvatarMood, type AvatarStatus } from './index'
import { getPersona } from './personas'

const API = '/api'
const CASE_ID = 'chest_tightness_draft'
// The case file has a name and age but no sex (flag F19). Stopgap for the demo until P2 adds it.
const CASE_SEX: Record<string, string> = { chest_tightness_draft: 'M' }
const PERSONA_OPTIONS = [
  ['reserved', 'Reserved, downplays concerns'],
  ['anxious', 'Anxious and talkative'],
  ['friendly', 'Friendly and sociable'],
  ['skeptical', 'Skeptical and questioning'],
] as const
const SESSION_LIMIT_MS = 5 * 60 * 1000 // same 5-minute limit as P1's demo
const MOOD_HOLD_MS = 9000 // a reaction fades back to the resting face after this

type Line = { role: 'student' | 'patient'; text: string; idx: number | null }
type Phase = 'idle' | 'connecting' | 'live' | 'ending' | 'done'

interface Criterion {
  id: string
  title: string
  score: number | null
  anchor?: string
  rationale?: string
  actions: { text: string }[]
  strengths: { text: string }[]
}
interface Debrief {
  status: string
  mock?: boolean
  reason_codes: string[]
  criteria: Criterion[]
}

interface Call {
  id: string
  pc: RTCPeerConnection
  dc: RTCDataChannel
  mic: MediaStream
  turn: number
  items: Map<string, number> // input item id → turn
  responses: Map<string, number> // response id → turn
  pending: number[]
  partial: Map<string, string> // response id → transcript so far
  // A patient answer counts as delivered ("final") only once its audio has finished playing
  // (output_audio_buffer.stopped). The grader refuses to score undelivered generated text.
  finished: Map<string, { text: string; idx: number | null }> // generated, audio still playing
  played: Set<string> // audio finished before response.done arrived
  posts: Promise<unknown>
  incomplete: boolean
  timer: number
  events: AbortController
}

function rid() {
  return crypto.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
}

function Live() {
  const [studentId, setStudentId] = useState('demo-student')
  const [token, setToken] = useState('')
  const [persona, setPersona] = useState('anxious')
  const [phase, setPhase] = useState<Phase>('idle')
  const [error, setError] = useState('')
  const [lines, setLines] = useState<Line[]>([])
  const [log, setLog] = useState<string[]>([])
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [patient, setPatient] = useState<{ name?: string; age?: number | null; sex?: string }>({ sex: CASE_SEX[CASE_ID] })
  const [mood, setMood] = useState<string | null>(null)
  const [intensity, setIntensity] = useState<number | null>(null)
  const [moodSource, setMoodSource] = useState<'resting' | 'P2 events' | 'patient words'>('resting')
  const [speaking, setSpeaking] = useState(false)
  const [avatarStatus, setAvatarStatus] = useState<AvatarStatus>('loading')
  const [muted, setMuted] = useState(false)
  const [typed, setTyped] = useState('')
  const [debrief, setDebrief] = useState<Debrief | null>(null)
  const [sessionId, setSessionId] = useState('')
  const call = useRef<Call | null>(null)
  const audio = useRef<HTMLAudioElement>(null)
  const moodTimer = useRef(0)
  const p2Moods = useRef(false)
  const speechStoppedAt = useRef<number | null>(null)

  const note = (t: string) => setLog((l) => [`${new Date().toLocaleTimeString()} ${t}`, ...l].slice(0, 60))

  async function api<T>(path: string, body?: unknown, timeoutMs = 15000): Promise<T> {
    const r = await fetch(API + path, {
      method: body === undefined ? 'GET' : 'POST',
      headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), 'X-Medlearn-Token': token },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeoutMs),
    })
    const data = await r.json().catch(() => ({}))
    if (!r.ok) {
      const detail = typeof data.detail === 'string' ? data.detail : `HTTP ${r.status}`
      if (r.status === 403 && detail.startsWith('Local access'))
        throw new Error('Backend refused the dev server (F25). Set MEDLEARN_STUDENT_TOKENS in .env, restart uvicorn, and enter the token here.')
      if (r.status === 403 && detail === 'Invalid student credentials')
        throw new Error('Wrong or missing access token for this student ID (see MEDLEARN_STUDENT_TOKENS in .env).')
      throw new Error(detail)
    }
    return data as T
  }

  function showMood(tag: string | null, value: number | null, source: typeof moodSource) {
    clearTimeout(moodTimer.current)
    setMood(tag)
    setIntensity(value)
    setMoodSource(source)
    if (tag)
      moodTimer.current = window.setTimeout(() => {
        setMood(null)
        setIntensity(null)
        setMoodSource('resting')
      }, MOOD_HOLD_MS)
  }

  // Fallback until P2 sends moods: read the patient's own sentence ("I'm a bit worried…").
  function moodFromWords(text: string) {
    if (p2Moods.current) return
    const resting = getPersona(persona).restingMood
    const m = toAvatarMood(text, resting)
    if (m !== resting) showMood(m, moodIntensity(text), 'patient words')
  }

  function save(c: Call, role: Line['role'], text: string, idx: number | null, extra: Record<string, unknown>) {
    const endpoint = idx ? (role === 'student' ? 'turn' : 'patient_turn') : 'transcript_fragment'
    const body: Record<string, unknown> = {
      text,
      turn_idx: idx,
      occurred_at: new Date().toISOString(),
      association_status: idx ? 'matched' : 'unmatched',
      event_id: rid(),
      ...extra,
    }
    if (!idx) {
      body.role = role
      c.incomplete = true
    }
    c.posts = c.posts
      .then(() => api(`/sessions/${encodeURIComponent(c.id)}/${endpoint}`, body))
      .catch((e: Error) => {
        c.incomplete = true
        note(`Transcript save failed: ${e.message}`)
      })
  }

  function addLine(line: Line) {
    setLines((ls) => [...ls, line])
  }

  function onRealtime(c: Call, raw: MessageEvent) {
    let e: any
    try {
      e = JSON.parse(raw.data)
    } catch {
      return
    }
    switch (e.type) {
      case 'input_audio_buffer.speech_stopped':
        speechStoppedAt.current = performance.now()
        break
      case 'input_audio_buffer.committed': {
        const idx = ++c.turn
        c.items.set(e.item_id, idx)
        c.pending.push(idx)
        break
      }
      case 'conversation.item.input_audio_transcription.completed': {
        const idx = c.items.get(e.item_id) ?? null
        if (e.transcript) {
          addLine({ role: 'student', text: e.transcript, idx })
          save(c, 'student', e.transcript, idx, { source: 'voice', delivery_status: 'final' })
        }
        break
      }
      case 'response.created':
        if (e.response?.id && c.pending.length === 1) c.responses.set(e.response.id, c.pending.shift()!)
        else {
          c.pending = []
          c.incomplete = true
        }
        break
      case 'output_audio_buffer.started':
        if (speechStoppedAt.current !== null) {
          note(`Answer started ${Math.round(performance.now() - speechStoppedAt.current)} ms after you stopped talking`)
          speechStoppedAt.current = null
        }
        break
      case 'response.output_audio_transcript.delta':
        if (e.response_id && e.delta) {
          const text = (c.partial.get(e.response_id) ?? '') + e.delta
          c.partial.set(e.response_id, text)
          moodFromWords(text)
        }
        break
      case 'response.done': {
        const r = e.response ?? {}
        const text = c.partial.get(r.id)
        const idx = c.responses.get(r.id) ?? null
        if (text) {
          addLine({ role: 'patient', text, idx })
          if (r.status !== 'completed') {
            save(c, 'patient', text, idx, { source: 'voice', delivery_status: 'interrupted' })
          } else if (c.played.has(r.id)) {
            c.played.delete(r.id)
            save(c, 'patient', text, idx, { source: 'voice', delivery_status: 'final' })
          } else c.finished.set(r.id, { text, idx })
        }
        if (r.status !== 'completed') c.incomplete = true
        c.partial.delete(r.id)
        c.responses.delete(r.id)
        break
      }
      case 'output_audio_buffer.stopped': {
        const done = c.finished.get(e.response_id)
        if (done) {
          c.finished.delete(e.response_id)
          save(c, 'patient', done.text, done.idx, { source: 'voice', delivery_status: 'final' })
        } else if (e.response_id) c.played.add(e.response_id)
        break
      }
      case 'output_audio_buffer.cleared': // the student interrupted: the rest of the answer was not heard
        if (e.response_id && c.finished.has(e.response_id)) {
          const done = c.finished.get(e.response_id)!
          c.finished.delete(e.response_id)
          save(c, 'patient', done.text, done.idx, { source: 'voice', delivery_status: 'interrupted' })
        }
        c.incomplete = true
        break
      case 'error':
        c.incomplete = true
        note(`OpenAI error: ${e.error?.message ?? 'unknown'}`)
        break
    }
  }

  // Mood events from P2 (SSE). fetch() instead of EventSource so the token header can be sent.
  async function listen(c: Call) {
    try {
      const r = await fetch(`${API}/sessions/${encodeURIComponent(c.id)}/events`, {
        headers: { 'X-Medlearn-Token': token },
        signal: c.events.signal,
      })
      if (!r.ok || !r.body) return
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader()
      let buf = ''
      for (;;) {
        const { value, done } = await reader.read()
        if (done) break
        buf += value
        let cut
        while ((cut = buf.indexOf('\n\n')) >= 0) {
          const block = buf.slice(0, cut)
          buf = buf.slice(cut + 2)
          const type = /^event: (.*)$/m.exec(block)?.[1]
          const data = /^data: (.*)$/m.exec(block)?.[1]
          if (type !== 'mood' || !data) continue
          try {
            const ev = JSON.parse(data)
            const tag = ev.tag ?? ev.mood ?? ev.payload?.tag ?? null
            const value = ev.intensity ?? ev.payload?.intensity ?? null
            if (tag) {
              p2Moods.current = true
              showMood(tag, typeof value === 'number' ? value : null, 'P2 events')
            }
          } catch {
            /* ignore malformed event */
          }
        }
      }
    } catch {
      /* aborted at the end of the call */
    }
  }

  async function start() {
    if (call.current) return
    setError('')
    setLines([])
    setDebrief(null)
    setPhase('connecting')
    p2Moods.current = false
    showMood(null, null, 'resting')
    let mic: MediaStream | null = null
    let pc: RTCPeerConnection | null = null
    try {
      mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      pc = new RTCPeerConnection()
      mic.getAudioTracks().forEach((t) => pc!.addTrack(t, mic!))
      const dc = pc.createDataChannel('oai-events')
      pc.ontrack = (e) => {
        const remote = e.streams[0]
        if (audio.current) {
          audio.current.srcObject = remote // P1's playback path, untouched by the avatar
          audio.current.play().catch(() => note('Audio playback blocked; click the page.'))
        }
        setStream(remote) // the avatar only listens
      }
      const offer = await pc.createOffer()
      await pc.setLocalDescription(offer)
      const session = await api<{ session_id: string }>('/sessions', {
        student_id: studentId,
        case_id: CASE_ID,
        persona_id: persona,
        mode: 'voice',
      })
      const c: Call = {
        id: session.session_id,
        pc,
        dc,
        mic,
        turn: 0,
        items: new Map(),
        responses: new Map(),
        pending: [],
        partial: new Map(),
        finished: new Map(),
        played: new Set(),
        posts: Promise.resolve(),
        incomplete: false,
        timer: 0,
        events: new AbortController(),
      }
      call.current = c
      setSessionId(c.id)
      note(`Session ${c.id} created`)
      api<{ session: { patient: { name?: string; age?: number | null } } }>(`/sessions/${encodeURIComponent(c.id)}/conversation`)
        .then((d) => setPatient({ ...d.session.patient, sex: CASE_SEX[CASE_ID] }))
        .catch(() => undefined)
      dc.onmessage = (ev) => onRealtime(c, ev)
      dc.onopen = () => {
        setPhase('live')
        note('Connected. Speak, or type below.')
        c.timer = window.setTimeout(() => end('Five-minute limit reached.'), SESSION_LIMIT_MS)
      }
      dc.onclose = () => {
        if (call.current === c) end('Voice channel closed.')
      }
      pc.onconnectionstatechange = () => {
        if (pc!.connectionState === 'failed' && call.current === c) end('Voice connection failed.')
      }
      listen(c)
      const answer = await api<{ sdp: string; model: string }>('/voice/realtime', { session_id: c.id, sdp: offer.sdp }, 30000)
      await pc.setRemoteDescription({ type: 'answer', sdp: answer.sdp })
      note(`Voice model: ${answer.model}`)
    } catch (e) {
      setError((e as Error).message)
      if (call.current) await end('Start failed.')
      else {
        mic?.getTracks().forEach((t) => t.stop())
        pc?.close()
        setPhase('idle')
      }
    }
  }

  async function end(reason = 'Session ended.') {
    const c = call.current
    if (!c) return
    call.current = null
    setPhase('ending')
    clearTimeout(c.timer)
    note(reason)
    // Give the last transcripts a moment to arrive, like P1's page does.
    await new Promise((r) => setTimeout(r, 1200))
    if (c.partial.size) c.incomplete = true
    // Answers whose audio never finished: keep them, but marked as not delivered.
    for (const done of c.finished.values()) {
      save(c, 'patient', done.text, done.idx, { source: 'voice', delivery_status: 'generated_unverified' })
      c.incomplete = true
    }
    c.finished.clear()
    c.mic.getTracks().forEach((t) => t.stop())
    c.dc.onclose = null
    c.dc.close()
    c.pc.close()
    c.events.abort()
    setStream(null)
    if (audio.current) audio.current.srcObject = null
    showMood(null, null, 'resting')
    await c.posts
    try {
      note('Assessing the interview (can take a minute)…')
      await api(`/sessions/${encodeURIComponent(c.id)}/end`, {
        diagnosis: '',
        reflection: {},
        transcript_complete: !c.incomplete, // the grader only scores a transcript marked complete
      }, 210000)
      setDebrief(await api<Debrief>(`/sessions/${encodeURIComponent(c.id)}/debrief`))
    } catch (e) {
      setError(`Assessment did not finish: ${(e as Error).message}`)
    }
    setPhase('done')
  }

  function sendTyped(ev: FormEvent) {
    ev.preventDefault()
    const c = call.current
    const text = typed.trim()
    if (!c || !text || c.dc.readyState !== 'open') return
    const idx = ++c.turn
    c.pending.push(idx)
    c.dc.send(JSON.stringify({ type: 'conversation.item.create', item: { type: 'message', role: 'user', content: [{ type: 'input_text', text }] } }))
    c.dc.send(JSON.stringify({ type: 'response.create' }))
    addLine({ role: 'student', text, idx })
    save(c, 'student', text, idx, { source: 'typed', delivery_status: 'final' })
    setTyped('')
  }

  function toggleMute() {
    const track = call.current?.mic.getAudioTracks()[0]
    if (!track) return
    track.enabled = !track.enabled
    setMuted(!track.enabled)
  }

  useEffect(() => () => void end('Page closed.'), []) // eslint-disable-line react-hooks/exhaustive-deps

  const busy = phase === 'connecting' || phase === 'live' || phase === 'ending'
  const name = patient.name ?? 'Patient'

  return (
    <main className="min-h-screen bg-slate-100 p-4 text-slate-900 md:p-8">
      <div className="mx-auto grid max-w-6xl gap-4 md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <section className="flex flex-col overflow-hidden rounded-2xl bg-white shadow-sm">
          <div className="relative aspect-square w-full bg-gradient-to-b from-slate-200 to-slate-300">
            <Avatar
              className="absolute inset-0"
              patient={patient}
              persona={persona}
              mood={mood}
              moodIntensity={intensity}
              stream={stream}
              onStatus={setAvatarStatus}
              onSpeakingChange={setSpeaking}
            />
            <div className="absolute left-3 top-3 rounded-full bg-white/85 px-3 py-1 text-sm font-medium">
              {name}
              {patient.age ? `, ${patient.age}` : ''}
            </div>
            {speaking && (
              <div className="absolute bottom-3 left-3 rounded-full bg-emerald-600/90 px-3 py-1 text-sm text-white">Speaking…</div>
            )}
          </div>
          <div className="flex flex-wrap gap-2 p-3 text-xs text-slate-500">
            <span>Avatar: {avatarStatus}</span>
            <span>· Mood: {mood ? `${toAvatarMood(mood, 'neutral')} (${Math.round((intensity ?? moodIntensity(mood)) * 100)}%)` : getPersona(persona).restingMood}</span>
            <span>· Source: {moodSource}</span>
          </div>
        </section>

        <section className="flex min-h-0 flex-col gap-4">
          <div className="rounded-2xl bg-white p-4 shadow-sm">
            <h1 className="text-2xl font-semibold">Bedside · history-taking</h1>
            <p className="mt-1 text-sm text-slate-500">
              Take the history of a patient with chest tightness. Demo case, not medically reviewed. 5-minute limit.
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <label className="text-sm">
                Student ID
                <input className="mt-1 w-full rounded border px-2 py-1" value={studentId} disabled={busy} onChange={(e) => setStudentId(e.target.value)} />
              </label>
              <label className="text-sm">
                Access token
                <input className="mt-1 w-full rounded border px-2 py-1" type="password" value={token} disabled={busy} onChange={(e) => setToken(e.target.value)} />
              </label>
              <label className="text-sm">
                Patient behaviour
                <select className="mt-1 w-full rounded border px-2 py-1" value={persona} disabled={busy} onChange={(e) => setPersona(e.target.value)}>
                  {PERSONA_OPTIONS.map(([id, label]) => (
                    <option key={id} value={id}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <button className="rounded bg-slate-900 px-4 py-2 text-white disabled:opacity-40" disabled={busy || !studentId.trim()} onClick={start}>
                {phase === 'connecting' ? 'Connecting…' : 'Start interview'}
              </button>
              <button className="rounded border px-4 py-2 disabled:opacity-40" disabled={phase !== 'live'} onClick={() => end()}>
                End & get feedback
              </button>
              <button className="rounded border px-4 py-2 disabled:opacity-40" disabled={phase !== 'live'} onClick={toggleMute}>
                {muted ? 'Unmute mic' : 'Mute mic'}
              </button>
            </div>
            {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
          </div>

          <div className="flex min-h-[220px] flex-1 flex-col rounded-2xl bg-white p-4 shadow-sm">
            <h2 className="font-semibold">Conversation</h2>
            <ol className="mt-2 max-h-72 flex-1 space-y-2 overflow-auto text-sm">
              {lines.map((l, i) => (
                <li key={i} className={l.role === 'student' ? 'text-slate-900' : 'text-emerald-800'}>
                  <b>{l.role === 'student' ? 'You' : name}:</b> {l.text}
                </li>
              ))}
              {!lines.length && <li className="text-slate-400">The transcript appears here.</li>}
            </ol>
            <form className="mt-2 flex gap-2" onSubmit={sendTyped}>
              <input className="flex-1 rounded border px-2 py-1" placeholder="Or type a question" value={typed} disabled={phase !== 'live'} onChange={(e) => setTyped(e.target.value)} />
              <button className="rounded border px-3 disabled:opacity-40" disabled={phase !== 'live' || !typed.trim()}>
                Send
              </button>
            </form>
          </div>

          {(phase === 'ending' || debrief) && (
            <div className="rounded-2xl bg-white p-4 shadow-sm">
              <h2 className="font-semibold">Feedback</h2>
              {!debrief && <p className="mt-1 text-sm text-slate-500">Assessing the interview…</p>}
              {debrief && (
                <>
                  <p className="mt-1 text-sm text-slate-500">
                    Status: {debrief.status.replaceAll('_', ' ')}
                    {debrief.reason_codes.length ? ` · ${debrief.reason_codes.join(', ').replaceAll('_', ' ')}` : ''}
                    {debrief.mock ? ' · mock mode, no real scores' : ''}
                  </p>
                  <ul className="mt-2 space-y-2 text-sm">
                    {debrief.criteria.map((c) => (
                      <li key={c.id} className="rounded border p-2">
                        <div className="flex justify-between gap-2">
                          <b>{c.title}</b>
                          <span>{c.score === null ? 'n/a' : `${c.score} / 2`}</span>
                        </div>
                        {c.rationale && <p className="text-slate-600">{c.rationale}</p>}
                        {c.actions.map((a, i) => (
                          <p key={i} className="text-amber-800">
                            Try next time: {a.text}
                          </p>
                        ))}
                      </li>
                    ))}
                  </ul>
                  <p className="mt-2 text-xs text-slate-500">
                    Full review with transcript citations: open <code>http://localhost:8000/coach</code> and load session {sessionId}.
                  </p>
                </>
              )}
            </div>
          )}

          <details className="rounded-2xl bg-white p-4 text-xs text-slate-500 shadow-sm">
            <summary>Activity log</summary>
            <ul className="mt-2 space-y-1 font-mono">
              {log.map((l, i) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          </details>
        </section>
      </div>
      <audio ref={audio} autoPlay />
    </main>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Live />
  </StrictMode>,
)
