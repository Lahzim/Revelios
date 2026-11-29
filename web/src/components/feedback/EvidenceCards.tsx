import { useState } from 'react'
import Accordion, { Chevron } from '../ui/Accordion'
import GlassPanel from '../ui/GlassPanel'
import type { MockReport } from '../../types'
import TextLink from './TextLink'

const CARD = 'flex min-w-0 flex-[1_1_440px] animate-rise flex-col gap-1.5 p-6 [--glass-alpha:.78]'
const H2 = 'm-0 mb-2 text-[20px] font-light tracking-[-0.2px]'
const TAG = { pale: 'bg-pale-soft text-primary-press', cream: 'bg-canvas-cream text-ink-secondary' }

// D-Feedback "Covered · with evidence": each item expands to the transcript turns behind it.
export function CoveredCard({ report, patient }: { report: MockReport; patient: string }) {
  const [open, setOpen] = useState(0)
  return (
    <GlassPanel className={`${CARD} [animation-delay:.08s]`}>
      <h2 className={H2}>Covered · with evidence</h2>
      {report.covered.map((c, i) => {
        const o = open === i
        return (
          <Accordion
            key={c.k}
            open={o}
            onToggle={() => setOpen(o ? -1 : i)}
            chevron="none"
            summary={
              <span className="flex flex-col gap-1 leading-[normal]">
                <span className="flex w-full items-center justify-between gap-2">
                  <span>{c.k}</span>
                  <span className="flex items-center gap-2.5">
                    <span className={`rounded-full px-[9px] py-[3px] text-[12px] ${TAG[c.tone]}`}>{c.tag}</span>
                    <span className="font-light">
                      <Chevron open={o} />
                    </span>
                  </span>
                </span>
                <span className="text-[15px] font-light text-ink-secondary">“{c.quote}”</span>
              </span>
            }
          >
            {c.ctx.map((x) => (
              <div key={x.n} className="flex gap-2.5 text-[14px] leading-[1.45]">
                <span className="w-[54px] flex-none text-ink-mute tabular-nums">turn {x.n}</span>
                <span className={x.role === 'student' ? 'text-primary' : 'text-ink'}>
                  <strong className="font-normal">{x.role === 'student' ? 'You' : patient}:</strong> {x.text}
                </span>
              </div>
            ))}
            <span className="text-[14px] text-ink-secondary">{c.note}</span>
            <TextLink to="practise" className="text-[14px]">
              Replay this moment →
            </TextLink>
          </Accordion>
        )
      })}
    </GlassPanel>
  )
}

// D-Feedback "Missed · worth asking next time".
export function MissedCard({ report }: { report: MockReport }) {
  const [open, setOpen] = useState(-1)
  return (
    <GlassPanel className={`${CARD} [animation-delay:.16s]`}>
      <h2 className={H2}>Missed · worth asking next time</h2>
      {report.missed.map((k, i) => {
        const o = open === i
        return (
          <Accordion key={k} open={o} onToggle={() => setOpen(o ? -1 : i)} tone="warm" summary={k}>
            <span className="text-[14px] text-ink-secondary">
              A question that would have opened it: <em>{report.missedHint}</em>
            </span>
            <TextLink to="practise" className="text-[14px]">
              Practise this topic →
            </TextLink>
          </Accordion>
        )
      })}
    </GlassPanel>
  )
}
