import { useEffect, useRef, type ReactNode } from 'react'
import type { TranscriptLine } from '../../types'
import GlassPanel from '../ui/GlassPanel'

interface Props {
  lines: TranscriptLine[]
  patientName: string
  clock: string
  onBack?: () => void // set while a saved conversation is shown instead of the live one
  className?: string
  children: ReactNode // typing box and buttons
}

// D2-Practise left column. Follows the newest line. Text mode keeps the older Conversation.tsx.
export default function ConversationPanel({ lines, patientName, clock, onBack, className = '', children }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const last = lines[lines.length - 1]?.text
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }, [lines.length, last])

  return (
    <GlassPanel as="aside" aria-label="Conversation" className={`box-border flex h-[560px] min-w-0 flex-col gap-3 p-[22px] ${className}`}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="m-0 text-xl font-normal">{onBack ? 'Saved conversation' : 'Conversation'}</h2>
        {!onBack && <span className="text-[13px] text-ink-secondary tabular-nums">{clock}</span>}
      </div>
      {onBack && (
        <button type="button" onClick={onBack} className="min-h-11 cursor-pointer self-start rounded-full border border-hairline bg-white px-4 text-sm text-ink-secondary">
          ← Back to live conversation
        </button>
      )}
      <div ref={box} role="log" aria-label="Transcript" tabIndex={0} className="flex flex-1 flex-col gap-2.5 overflow-y-auto pr-1">
        {lines.map((l, i) => {
          const patient = l.role === 'patient'
          return (
            <div
              key={i}
              className={`max-w-[88%] px-3 py-2.5 text-[15px] leading-[1.4] break-words whitespace-pre-wrap ${
                patient ? 'self-start rounded-[14px_14px_14px_4px] border border-hairline bg-white' : 'self-end rounded-[14px_14px_4px_14px] bg-pale-soft'
              }`}
            >
              <span className="mb-0.5 block text-xs text-ink-secondary">
                {patient ? patientName : 'You'}
                {l.t === 'partial transcript' && ' · partly heard'}
              </span>
              {l.text}
            </div>
          )
        })}
      </div>
      {children}
    </GlassPanel>
  )
}
