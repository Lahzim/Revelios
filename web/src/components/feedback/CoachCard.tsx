import { useState } from 'react'
import { Collapse } from '../ui/Accordion'
import GlassPanel from '../ui/GlassPanel'
import type { MockReport } from '../../types'

const TABS = [
  ['wentWell', 'What went well'],
  ['tryNext', 'Try next time'],
] as const

// D-Feedback coach card: two tabs, each with a weaker/stronger example behind "Show an example".
export default function CoachCard({ report }: { report: MockReport }) {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('wentWell')
  const [example, setExample] = useState(false)
  const coach = report[tab]
  return (
    <GlassPanel className="flex min-w-0 flex-[1_1_440px] animate-rise flex-col gap-3.5 p-6 [--glass-alpha:.78] [animation-delay:.24s]">
      <div role="tablist" className="flex gap-1">
        {TABS.map(([id, label]) => {
          const on = tab === id
          return (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => setTab(id)}
              className={`min-h-10 cursor-pointer rounded-full border px-3.5 text-[15px] font-normal ${
                on ? 'border-ink bg-ink text-white' : 'border-hairline bg-white text-ink'
              }`}
            >
              {label}
            </button>
          )
        })}
      </div>
      <p role="tabpanel" className="m-0 text-[17px] leading-normal text-ink">
        {coach.text}
      </p>
      <button
        type="button"
        aria-expanded={example}
        onClick={() => setExample(!example)}
        className="min-h-10 cursor-pointer self-start rounded-full border border-primary bg-white px-3.5 text-[14px] font-normal text-primary"
      >
        {example ? 'Hide example' : 'Show an example'}
      </button>
      <Collapse open={example}>
        <div className="grid grid-cols-2 gap-2.5">
          <div className="rounded-card bg-canvas-cream p-3.5">
            <span className="mb-1 block text-[12px] text-ink-secondary">Weaker</span>
            {coach.weak}
          </div>
          <div className="rounded-card bg-pale-soft p-3.5">
            <span className="mb-1 block text-[12px] text-primary-press">Stronger</span>
            {coach.strong}
          </div>
        </div>
      </Collapse>
    </GlassPanel>
  )
}
