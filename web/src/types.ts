// PROVISIONAL until contracts/ lands.
// Mirrors the PROVISIONAL models in engine/router.py, engine/core.py, grader/router.py and
// fixtures/demo_events.json, cross-checked against ROADMAP.md §1 "Contracts".
// When P2's contracts/ arrive, replace this file with their shapes.

export type SessionMode = 'voice' | 'text' | 'eval'
// "full" is not emitted by the stub engine yet; it is in ROADMAP §1 (stages vague/partial/full).
export type Stage = 'none' | 'vague' | 'partial' | 'full'
export type Role = 'student' | 'patient'

// ---- REST: engine (P2) ----

// All fields have server-side defaults.
export interface CreateSessionIn {
  student_id?: string
  case_id?: string
  persona_id?: string
  mode?: SessionMode
}

export interface CreateSessionOut {
  session_id: string
  instructions: string
  voice: string
}

export interface RecallIn {
  topic: string
}

export interface RecallOut {
  fact_id: string | null
  stage: Stage
  text: string
}

// Body of /turn, /patient_turn and /text_turn.
export interface TextIn {
  text: string
}

// Response of /turn and /patient_turn.
export interface OkOut {
  ok: boolean
}

export interface TextTurnOut {
  patient_text: string
  unlocked: string | null
  stage: Stage
  trust: number
}

// ---- REST: grader (P3) ----

export interface EndIn {
  diagnosis?: string
  reflection?: Record<string, string> // question -> answer
}

export interface CoveredFact {
  fact_id: string
  stage: Stage
  evidence: string
  certain: boolean
}

export interface Report {
  session_id: string
  case_id: string
  diagnosis_given: string
  diagnosis_correct: boolean | null
  covered: CoveredFact[]
  missed: unknown[] // TODO: shape not defined yet (grader stub returns [])
  reflection: Record<string, string>
  feedback: string
  stub?: boolean
}

export interface Progress {
  student_id: string
  sessions: number
  history: { session_id: string; covered: number }[]
}

// ---- SSE: GET /sessions/{id}/events ----

// ROADMAP §1 has transcript{role, text, t}; the code does not emit `t` yet, so it is left out.
export interface TranscriptEvent {
  type: 'transcript'
  role: Role
  text: string
}

export interface MoodEvent {
  type: 'mood'
  tag: string
}

export interface UnlockEvent {
  type: 'unlock'
  fact_id: string
  stage: Stage
}

// Not emitted by the stub engine yet; shape from ROADMAP §1 and fixtures/demo_events.json.
export interface TrustEvent {
  type: 'trust'
  value: number
  delta: number
  reason: string
}

// ROADMAP §1 has flag{type, detail}. Its `type` would clash with the event discriminator,
// so it is named `flag_type` here. Wire name to be fixed by P2's contracts.
export interface FlagEvent {
  type: 'flag'
  flag_type: string
  detail: string
}

// From CLAUDE.md §3: the engine emits persona_update{instructions}; only P1's hook forwards it.
export interface PersonaUpdateEvent {
  type: 'persona_update'
  instructions: string
}

// The server sends `event: ready` with data `{}` (no `type` field); use the SSE event name.
export interface ReadyEvent {
  type: 'ready'
}

export type SessionEvent =
  | TranscriptEvent
  | MoodEvent
  | UnlockEvent
  | TrustEvent
  | FlagEvent
  | PersonaUpdateEvent
  | ReadyEvent

// ---- Fixture: fixtures/demo_events.json ----

export interface DemoEventLog {
  _note?: string
  session_id: string
  events: SessionEvent[]
}
