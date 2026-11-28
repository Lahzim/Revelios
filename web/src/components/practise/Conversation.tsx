import { useEffect, useRef } from 'react'
import type { TranscriptLine } from '../../types'

// D-Practise right column. No line cap: the panel scrolls and follows the newest line, which slides in.
export default function Conversation({ lines, patientName }: { lines: TranscriptLine[]; patientName: string }) {
  const box = useRef<HTMLElement>(null)
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }, [lines.length])

  return (
    <aside
      ref={box}
      aria-label="Conversation"
      className="glass box-border flex max-h-[780px] max-w-[340px] flex-[1_1_280px] flex-col gap-1 overflow-y-auto rounded-panel p-5 [--glass-alpha:.74]"
    >
      <span className="pb-2 text-lg tracking-[-0.2px]">Conversation</span>
      {lines.map((l, i) => {
        const patient = l.role === 'patient'
        return (
          <div key={i} className={`flex gap-2.5 border-b border-hairline py-2 ${i === lines.length - 1 ? 'animate-in-right' : ''}`}>
            <span className={`w-[3px] flex-none rounded-[2px] ${patient ? 'bg-hairline-input' : 'bg-primary'}`} />
            <div className="min-w-0 flex-1">
              <div className="flex justify-between text-xs text-ink-mute">
                <span className={`font-normal ${patient ? 'text-ink' : 'text-primary'}`}>{patient ? patientName : 'You'}</span>
                <span className="tabular-nums">{l.t}</span>
              </div>
              <p className="mt-0.5 mb-0 text-sm leading-[1.45] text-ink">{l.text}</p>
            </div>
          </div>
        )
      })}
    </aside>
  )
}
