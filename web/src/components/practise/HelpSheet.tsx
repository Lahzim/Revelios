import { useEffect, useState } from 'react'
import { HELP_STEPS, HELP_TITLE, TECHNIQUE_TIPS } from '../../mock/help'
import GlassPanel from '../ui/GlassPanel'

// D-Practise Help: glass sheet over a dimmed backdrop. Closes on ×, Escape or a backdrop click.
export default function HelpSheet({ onClose }: { onClose: () => void }) {
  const [tip, setTip] = useState(0)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-[rgba(13,37,61,.18)] p-6"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <GlassPanel
        as="section"
        role="dialog"
        aria-modal="true"
        aria-label="Help"
        className="box-border flex w-[620px] max-w-full animate-sheet flex-col gap-5 rounded-sheet! p-8 [--glass-alpha:.86]"
      >
        <div className="flex items-center justify-between">
          <h2 className="m-0 text-[26px] font-light tracking-[-0.26px]">{HELP_TITLE}</h2>
          <button
            type="button"
            autoFocus
            onClick={onClose}
            aria-label="Close help"
            className="size-11 cursor-pointer rounded-full border border-hairline bg-white text-xl text-ink"
          >
            ×
          </button>
        </div>
        <div className="grid grid-cols-3 gap-3">
          {HELP_STEPS.map((s) => (
            <div key={s.n} className="rounded-card bg-canvas-soft p-4">
              <div className="text-[13px] text-primary">{s.n}</div>
              <div className="mt-1.5 text-[15px]">{s.text}</div>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {TECHNIQUE_TIPS.map((t, i) => (
            <button
              key={t.title}
              type="button"
              aria-pressed={i === tip}
              onClick={() => setTip(i)}
              className={`min-h-10 cursor-pointer rounded-full border px-3.5 text-sm font-normal ${
                i === tip ? 'border-primary bg-primary text-white' : 'border-hairline bg-white text-ink'
              }`}
            >
              {t.title}
            </button>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2.5">
          <div className="rounded-card bg-canvas-cream p-3.5">
            <span className="mb-1 block text-xs text-ink-secondary">Weaker</span>
            <span className="text-[15px]">{TECHNIQUE_TIPS[tip].weak}</span>
          </div>
          <div className="rounded-card bg-pale-soft p-3.5">
            <span className="mb-1 block text-xs text-primary-press">Stronger</span>
            <span className="text-[15px]">{TECHNIQUE_TIPS[tip].strong}</span>
          </div>
        </div>
      </GlassPanel>
    </div>
  )
}
