// <Avatar> — the only thing P4 imports. P4 decides where and how big it is; the avatar fills
// its parent. Inputs are things P1 and P2 already produce; nothing here calls the backend.
//
//   import { Avatar } from './avatar'
//   <Avatar patient={{ sex: 'M', age: 56 }} persona={session.persona_id} mood={lastMood?.tag}
//           stream={patientStream} audioLevel={audioLevel} />

import { useEffect, useRef, useState } from 'react'
import { Face2D } from './Face2D'
import { moodIntensity, toAvatarMood, type AvatarMood } from './moods'
import { getPersona } from './personas'
import { SLOTS, ageBand, modelBytes, normSex, slotKey } from './models'
import type { AvatarEngine } from './engine'

export type AvatarStatus = 'loading' | '3d' | '2d'

export interface AvatarPatient {
  /** "F" | "M" (also "female", "male", "woman", "man"). Missing → the persona's default. */
  sex?: string | null
  /** Years. <20 teen look · 20–59 adult · 60+ elderly. Missing → adult. */
  age?: number | null
}

export interface AvatarProps {
  /** Who the patient is (from the case). Picks the 3D model and the age look. */
  patient?: AvatarPatient | null
  /** P2 persona id, e.g. "anxious_talker" or "reserved_downplayer" (aliases "anxious", "reserved"). */
  persona: string
  /** Latest P2 MoodEvent.tag (free text). Unknown text falls back to the persona's resting face. */
  mood?: string | null
  /** 0–1, how strong the feeling is in this situation (a cold → ~0.3, a cancer result → ~0.9).
   *  Missing → read from the tag ("slightly…" 0.35, "very…" 0.9) or 0.6. */
  moodIntensity?: number | null
  /** P1 remote patient audio (RTCPeerConnection ontrack → e.streams[0]). Gives real lip shapes. */
  stream?: MediaStream | null
  /** P1 audioLevel 0–1. Used for the mouth when no stream is given, and by the 2D face. */
  audioLevel?: number
  /** Demo case only: a few-days-old bruise on the cheekbone (3D view). The case must explain it. */
  bruise?: boolean
  /** "auto" (default): 3D, with the 2D face only if 3D can't run. "2d" forces the 2D face. */
  mode?: 'auto' | '2d'
  className?: string
  onStatus?: (status: AvatarStatus) => void
  /** True while the patient's voice is heard in `stream` (e.g. for a "patient is talking" hint). */
  onSpeakingChange?: (speaking: boolean) => void
}

function hasWebGL(): boolean {
  try {
    const c = document.createElement('canvas')
    return !!(c.getContext('webgl2') ?? c.getContext('webgl'))
  } catch {
    return false
  }
}

export function Avatar({ patient, persona, mood, moodIntensity: intensityProp, stream, audioLevel = 0, bruise = false, mode = 'auto', className, onStatus, onSpeakingChange }: AvatarProps) {
  const p = getPersona(persona)
  const sex = normSex(patient?.sex) ?? p.defaultSex
  const band = ageBand(patient?.age)
  const slot = SLOTS[sex][band]
  const key = slotKey(sex, band)
  const avatarMood: AvatarMood = toAvatarMood(mood, p.restingMood)
  const intensity = moodIntensity(mood, intensityProp)
  const mountRef = useRef<HTMLDivElement>(null)
  const engineRef = useRef<AvatarEngine | null>(null)
  const [status, setStatus] = useState<AvatarStatus>('loading')
  const [speaking, setSpeaking] = useState(false)
  const onStatusRef = useRef(onStatus)
  onStatusRef.current = onStatus
  const onSpeakingRef = useRef(onSpeakingChange)
  onSpeakingRef.current = onSpeakingChange

  // Latest mood, so a freshly loaded engine starts with the current face.
  const latest = useRef({ avatarMood, intensity })
  latest.current = { avatarMood, intensity }

  // Create / recreate the 3D engine when the patient's model slot or the mode changes.
  // A persona change only changes the mood, so it doesn't reload the model.
  useEffect(() => {
    const node = mountRef.current
    if (!node || mode === '2d' || !hasWebGL()) {
      setStatus('2d')
      return
    }
    let cancelled = false
    let engine: AvatarEngine | null = null
    setStatus('loading')
    import('./engine')
      .then(({ AvatarEngine }) => AvatarEngine.create(node, slot, latest.current.avatarMood))
      .then((e) => {
        engine = e
        if (cancelled) return e.dispose()
        engineRef.current = e
        e.onSpeaking = setSpeaking
        e.setMood(latest.current.avatarMood, latest.current.intensity)
        setStatus('3d') // the effects below then attach the stream and audioLevel
      })
      .catch((err: unknown) => {
        console.warn('[avatar] 3D failed, using 2D face:', err)
        if (!cancelled) setStatus('2d')
      })
    return () => {
      cancelled = true
      engineRef.current = null
      engine?.dispose()
      setSpeaking(false)
    }
    // slot is derived from key; recreate only when key or mode changes.
  }, [key, mode])

  useEffect(() => {
    onStatusRef.current?.(status)
  }, [status])

  // Stop rendering while the avatar is scrolled away or hidden; resume when it's back.
  useEffect(() => {
    const node = mountRef.current
    if (!node || status !== '3d' || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(([entry]) => engineRef.current?.setVisible(entry.isIntersecting))
    io.observe(node)
    return () => io.disconnect()
  }, [status])

  useEffect(() => {
    onSpeakingRef.current?.(speaking)
  }, [speaking])

  useEffect(() => {
    if (status === '3d') engineRef.current?.setMood(avatarMood, intensity)
  }, [avatarMood, intensity, status])

  useEffect(() => {
    if (status !== '3d') return
    engineRef.current?.attachStream(stream ?? null).catch((err: unknown) => {
      console.warn('[avatar] lip-sync from stream failed, using audioLevel:', err)
    })
  }, [stream, status])

  useEffect(() => {
    if (status === '3d') engineRef.current?.setAudioLevel(audioLevel)
  }, [audioLevel, status])

  useEffect(() => {
    if (status === '3d') engineRef.current?.setBruise(bruise)
  }, [bruise, status])

  return (
    <div className={`relative h-full w-full overflow-hidden ${className ?? ''}`} data-avatar-status={status} data-avatar-speaking={speaking} data-avatar-model={key}>
      <div ref={mountRef} className="absolute inset-0" style={{ visibility: status === '3d' ? 'visible' : 'hidden' }} />
      {status === 'loading' && (
        <div className="absolute inset-0 flex items-center justify-center text-sm text-slate-400" role="status">
          Loading patient…
        </div>
      )}
      {status === '2d' && (
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="aspect-[10/11] h-4/5">
            <Face2D mood={avatarMood} mouth={audioLevel} skin={slot.skin} hair={slot.hair} />
          </div>
        </div>
      )}
    </div>
  )
}

/**
 * Optional: call early (e.g. on the briefing screen) so the 3D code and the patient's model are
 * already downloaded when <Avatar> mounts. Cuts the "Loading patient…" time to near zero.
 */
export function preloadAvatar(patient?: AvatarPatient | null, persona = 'anxious_talker'): void {
  const sex = normSex(patient?.sex) ?? getPersona(persona).defaultSex
  const slot = SLOTS[sex][ageBand(patient?.age)]
  void import('./engine')
  void modelBytes(slot.url).catch(() => undefined)
}
