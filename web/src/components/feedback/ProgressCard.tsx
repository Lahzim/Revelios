import { useState } from 'react'
import Button from '../ui/Button'
import GlassPanel from '../ui/GlassPanel'
import type { MockReport } from '../../types'

// D-Feedback "Your progress": filling bar, section chips that explain each section, next actions.
export default function ProgressCard({ report, patient }: { report: MockReport; patient: string }) {
  const [sec, setSec] = useState<string | null>(null)
  const { explored, total, sections } = report
  const picked = sections.find((s) => s.k === sec)
  return (
    <GlassPanel as="section" className="flex animate-rise flex-col gap-4 p-7 [--glass-alpha:.78] [animation-delay:.4s]">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="m-0 text-[20px] font-light tracking-[-0.2px]">Your progress</h2>
        <span className="flex items-baseline gap-1.5">
          <span className="text-[40px] font-light tracking-[-0.8px] tabular-nums">{explored}</span>
          <span className="text-[15px] text-ink-secondary">
            of {total} history sections explored with {patient}
          </span>
        </span>
      </div>
      <div role="img" aria-label={`${explored} of ${total} sections`} className="h-2 overflow-hidden rounded-full bg-hairline">
        <span
          className="block h-full animate-bar-fill rounded-full bg-linear-to-r from-primary to-primary-soft"
          style={{ width: `${total ? (explored / total) * 100 : 0}%` }}
        />
      </div>
      <div className="flex flex-wrap gap-2">
        {sections.map((s) => {
          const on = sec === s.k
          return (
            <button
              key={s.k}
              type="button"
              aria-pressed={on}
              onClick={() => setSec(on ? null : s.k)}
              className={`min-h-10 cursor-pointer rounded-full border px-3.5 text-[14px] font-normal ${
                on
                  ? 'border-ink bg-ink text-white'
                  : s.done
                    ? 'border-pale bg-pale-soft text-primary-press'
                    : 'border-hairline bg-white text-ink-secondary'
              }`}
            >
              {s.k}
            </button>
          )
        })}
      </div>
      <p aria-live="polite" className="m-0 min-h-[22px] text-[15px] text-ink-secondary">
        {picked ? `${picked.k}: ${picked.note}` : 'Select a section to see where you stand.'}
      </p>
      <div className="flex flex-wrap gap-3">
        <Button size="lg" to="choose">
          Practise again
        </Button>
        <Button size="lg" variant="secondary" to="practise">
          Read the guide on vague answers
        </Button>
      </div>
    </GlassPanel>
  )
}
