import type { ReactNode } from 'react'

// Grid-rows 0fr -> 1fr height animation. Closed content is inert (links inside are not focusable).
export function Collapse({ open, children }: { open: boolean; children: ReactNode }) {
  return (
    <div className="grid transition-[grid-template-rows] duration-[350ms] ease-smooth" style={{ gridTemplateRows: open ? '1fr' : '0fr' }}>
      <div className="overflow-hidden" inert={!open}>
        {children}
      </div>
    </div>
  )
}

export function Chevron({ open }: { open: boolean }) {
  return (
    <span aria-hidden="true" className={`inline-block text-primary transition-transform duration-300 ${open ? 'rotate-180' : ''}`}>
      ⌄
    </span>
  )
}

const TONE = {
  cool: 'bg-[rgba(246,249,252,.8)]', // Covered
  warm: 'bg-[rgba(245,233,212,.55)]', // Missed
}

interface Props {
  open: boolean
  onToggle: () => void
  summary: ReactNode
  children: ReactNode
  tone?: keyof typeof TONE
  chevron?: 'end' | 'none' // 'none' when summary places its own <Chevron/>
}

// Clickable row (white when open) that expands its body. Parent owns `open`.
export default function Accordion({ open, onToggle, summary, children, tone = 'cool', chevron = 'end' }: Props) {
  return (
    <div className={`rounded-card transition-colors duration-200 ${open ? 'bg-white' : TONE[tone]}`}>
      <button
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-2 border-0 bg-transparent px-4 py-3.5 text-left text-base font-normal text-ink transition-transform duration-200 hover:translate-x-[3px]"
      >
        <span className="min-w-0 flex-1">{summary}</span>
        {chevron === 'end' && <Chevron open={open} />}
      </button>
      <Collapse open={open}>
        <div className="flex flex-col gap-2 px-4 pb-4">{children}</div>
      </Collapse>
    </div>
  )
}
