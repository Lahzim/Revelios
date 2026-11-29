import GlassPanel from '../ui/GlassPanel'
import { useAnswers } from './answers'

// Diagnosis and reflection forms of FinishScreen (D2-Finish), shown side by side. The answers live in answers.ts.

const PANEL = 'flex min-w-0 flex-col gap-[18px] p-5 sm:p-[30px] [--glass-alpha:.84]'
const LABEL = 'flex flex-col gap-1.5 text-[14px] font-normal'
const FIELD = 'box-border rounded-input border border-hairline-input bg-white text-[15px] text-ink'
const TEXTAREA = `${FIELD} px-3 py-2.5`

function Heading({ step, children }: { step: string; children: string }) {
  return (
    <>
      <span className="text-sm font-normal text-primary-deep">{step}</span>
      <h2 className="m-0 text-[30px] leading-tight font-light tracking-[-0.6px]">{children}</h2>
    </>
  )
}

export function DiagnosisForm() {
  const [a, set] = useAnswers()
  return (
    <GlassPanel as="section" className={PANEL}>
      <Heading step="1 · Diagnosis">What do you think is going on?</Heading>
      <label className={LABEL}>
        Most likely diagnosis
        <input
          id="finish-diagnosis"
          type="text"
          placeholder="Your working diagnosis"
          value={a.diagnosis}
          onChange={(e) => set({ diagnosis: e.target.value })}
          className={`${FIELD} min-h-[46px] px-3`}
        />
      </label>
      <label className={LABEL}>
        Which answers point there?
        <textarea rows={6} value={a.evidence} onChange={(e) => set({ evidence: e.target.value })} className={TEXTAREA} />
      </label>
    </GlassPanel>
  )
}

export function ReflectionForm() {
  const [a, set] = useAnswers()
  return (
    <GlassPanel as="section" className={PANEL}>
      <Heading step="2 · Reflection">Three quick questions</Heading>
      <label className={LABEL}>
        1. What went well?
        <textarea rows={2} value={a.well} onChange={(e) => set({ well: e.target.value })} className={TEXTAREA} />
      </label>
      <label className={LABEL}>
        2. What would you ask differently?
        <textarea rows={2} value={a.differently} onChange={(e) => set({ differently: e.target.value })} className={TEXTAREA} />
      </label>
      <fieldset className="m-0 border-0 p-0">
        <legend className="mb-2 px-0.5 text-[14px] font-normal">3. How confident are you in your diagnosis?</legend>
        <div className="flex flex-wrap gap-2">
          {[1, 2, 3, 4, 5].map((n) => {
            const on = n === a.conf
            return (
              <button
                key={n}
                type="button"
                aria-pressed={on}
                onClick={() => set({ conf: n })}
                className={`size-12 cursor-pointer rounded-full border text-[15px] font-normal tabular-nums transition-colors duration-200 ${
                  on ? 'border-primary bg-primary text-white' : 'border-hairline-input bg-white text-ink'
                }`}
              >
                {n}
              </button>
            )
          })}
        </div>
      </fieldset>
    </GlassPanel>
  )
}
