import type { SessionEvent } from '../../types'

// Contract for P1's useRealtimeSession() (web/src/voice/). The fake in this folder matches it exactly,
// so PractiseScreen swaps to the real hook by changing one import line.

export type RealtimeStatus = 'idle' | 'connecting' | 'live' | 'ended' | 'error'

export interface RealtimeSession {
  start(): Promise<void> // call from a user gesture (first "Hold to talk" press): browsers gate mic and audio
  stop(): void
  pushToTalk(down: boolean): void // true on press, false on release (release sends the turn)
  status: RealtimeStatus
  onEvent(cb: (e: SessionEvent) => void): () => void // returns unsubscribe
  audioLevel: number // 0–1, the patient's voice; drives the avatar
}
