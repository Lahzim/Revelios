import { useState } from 'react'
import GlassPanel from '../ui/GlassPanel'
import Waveform from '../ui/Waveform'
import { REVIEW_LINES, REVIEW_WAVE } from '../../mock/supervisor'

// Mock playback: a 12s sweep over the waveform (no audio). Pause freezes the sweep; play after the end restarts.
// shortcut: under prefers-reduced-motion the sweep never runs or ends, swap for a real <audio> timeline when recordings exist.
function Player() {
  const [playing, setPlaying] = useState(false)
  const [run, setRun] = useState(0) // sweep key; 0 = never played
  const [ended, setEnded] = useState(false)
  const toggle = () => {
    if (!playing && (run === 0 || ended)) {
      setRun((r) => r + 1)
      setEnded(false)
    }
    setPlaying(!playing)
  }
  return (
    <div className="flex items-center gap-3">
      <button
        type="button"
        onClick={toggle}
        aria-label={playing ? 'Pause recording' : 'Play recording'}
        className="flex size-11 flex-none cursor-pointer items-center justify-center rounded-full border-0 bg-primary text-white"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
          <path d={playing ? 'M6 4h4v16H6zM14 4h4v16h-4z' : 'M7 4l13 8-13 8z'} />
        </svg>
      </button>
      <div aria-hidden="true" className="relative flex h-8 flex-1 items-center overflow-hidden">
        <Waveform bars={REVIEW_WAVE} level={1} color="#b9b9f9" gap={3} height={32} className="items-center!" />
        {run > 0 && (
          <span
            key={run}
            className="absolute inset-y-0 left-0 animate-play border-r-2 border-primary bg-[rgba(83,58,253,.18)]"
            style={{ animationPlayState: playing ? 'running' : 'paused' }}
            onAnimationEnd={() => {
              setPlaying(false)
              setEnded(true)
            }}
          />
        )}
      </div>
    </div>
  )
}

// `sel` remounts the player, so switching student resets playback without replaying the panel's rise.
export default function SessionReview({ name, sel }: { name: string; sel: number }) {
  return (
    <GlassPanel className="flex min-w-0 flex-[1_1_360px] animate-rise flex-col gap-3.5 p-6">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="m-0 text-[22px] font-light tracking-[-0.22px]">{name} with Klaus</h2>
        <span className="text-[13px] text-ink-mute">session 1</span>
      </div>
      <Player key={sel} />
      <div className="flex flex-col gap-2 text-[15px] leading-[1.45]">
        {REVIEW_LINES.map((l) => (
          <p key={l.n} className="m-0">
            <span className="text-xs text-ink-mute tabular-nums">{l.n} </span>
            <span className={`font-normal ${l.role === 'student' ? 'text-primary' : ''}`}>{l.role === 'student' ? name : 'Klaus'}:</span> {l.text}
          </p>
        ))}
      </div>
    </GlassPanel>
  )
}
