import { useCallback, useRef, useState } from 'react'
import { TRANSCRIPT, UNLOCKS } from '../../mock/session'
import type { SessionEvent } from '../../types'
import type { RealtimeSession, RealtimeStatus } from './realtimeTypes'

const REPLY_MS = 1000 // "Klaus is thinking…"
const MS_PER_CHAR = 55 // fake speech length, drives audioLevel

// Stand-in for P1's useRealtimeSession(): replays mock/session.ts, one exchange per hold-and-release.
// Assumes TRANSCRIPT alternates student, patient (it does).
export function useFakeRealtimeSession(): RealtimeSession {
  const [status, setStatusState] = useState<RealtimeStatus>('idle')
  const [audioLevel, setAudioLevel] = useState(0)
  const statusRef = useRef<RealtimeStatus>('idle')
  const listeners = useRef(new Set<(e: SessionEvent) => void>())
  const next = useRef(0) // index of the next TRANSCRIPT line
  const busy = useRef(false) // Klaus is answering: ignore releases
  const timeouts = useRef<number[]>([])
  const speaking = useRef<number | undefined>(undefined)

  const setStatus = useCallback((s: RealtimeStatus) => {
    statusRef.current = s
    setStatusState(s)
  }, [])

  const clearTimers = useCallback(() => {
    timeouts.current.forEach((t) => window.clearTimeout(t))
    timeouts.current = []
    window.clearInterval(speaking.current)
  }, [])

  const later = useCallback((ms: number, fn: () => void) => {
    timeouts.current.push(window.setTimeout(fn, ms))
  }, [])

  const emit = useCallback((e: SessionEvent) => listeners.current.forEach((cb) => cb(e)), [])

  const start = useCallback(async () => {
    if (statusRef.current === 'live') return
    clearTimers()
    next.current = 0
    busy.current = false
    setStatus('live')
  }, [clearTimers, setStatus])

  // Idempotent, and start() works again afterwards (StrictMode runs the unmount cleanup once in dev).
  const stop = useCallback(() => {
    clearTimers()
    busy.current = false
    setAudioLevel(0)
    setStatus('ended')
  }, [clearTimers, setStatus])

  const pushToTalk = useCallback(
    (down: boolean) => {
      if (down || statusRef.current !== 'live' || busy.current) return
      const you = TRANSCRIPT[next.current]
      const klaus = TRANSCRIPT[next.current + 1]
      if (!you) return // mock used up: holding does nothing
      next.current += 2
      emit({ type: 'transcript', role: you.role, text: you.text })
      if (!klaus) return
      busy.current = true
      later(REPLY_MS, () => {
        emit({ type: 'transcript', role: klaus.role, text: klaus.text })
        if (klaus.unlock) emit({ type: 'unlock', fact_id: klaus.unlock, stage: UNLOCKS[klaus.unlock].stage })
        speaking.current = window.setInterval(() => setAudioLevel(0.3 + Math.random() * 0.7), 80)
        later(Math.max(1200, klaus.text.length * MS_PER_CHAR), () => {
          window.clearInterval(speaking.current)
          setAudioLevel(0)
          busy.current = false
        })
      })
    },
    [emit, later],
  )

  const onEvent = useCallback((cb: (e: SessionEvent) => void) => {
    listeners.current.add(cb)
    return () => {
      listeners.current.delete(cb)
    }
  }, [])

  return { start, stop, pushToTalk, status, onEvent, audioLevel }
}
