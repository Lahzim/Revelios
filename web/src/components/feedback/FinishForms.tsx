import Button from '../ui/Button'
import GlassPanel from '../ui/GlassPanel'
import { useAnswers } from './answers'

// Diagnosis and reflection forms, shared by FinishScreen (D-Finish) and the Feedback step tabs (D-Feedback).
// `finish` switches to the D-Finish copy: "Step N" label, 40px title, longer confidence legend, arrow on the CTA.
interface Props {
  finish?: boolean
  onNext: () => void
  className?: string
}

const LABEL = 'flex flex-col gap-1.5 text-[14px] font-normal'
const FIELD = 'box-border rounded-input border border-hairline-input bg-white text-[15px] text-ink'
const TEXTAREA = `${FIELD} px-3 py-2.5`

function Heading({ finish, step, children }: { finish?: boolean; step: string; children: string }) {
  return (
    <>
      {finish && <span className="text-[13px] font-normal text-primary-deep">{step}</span>}
      <h1 className={`m-0 font-light ${finish ? 'text-[40px] leading-[1.1] tracking-[-0.8px]' : 'text-[32px] tracking-[-0.64px]'}`}>{children}</h1>
    </>
  )
}

export function DiagnosisForm({ finish, onNext, className = '' }: Props) {
  const [a, set] = useAnswers()
  return (
    <GlassPanel as="section" className={`flex animate-rise flex-col gap-[18px] p-8 ${className}`}>
      <Heading finish={finish} step="Step 1 · Diagnosis">
        What do you think is going on?
      </Heading>
      <label className={LABEL}>
        Most likely diagnosis
        <input
          type="text"
          placeholder="Your working diagnosis"
          value={a.diagnosis}
          onChange={(e) => set({ diagnosis: e.target.value })}
          className={`${FIELD} min-h-[46px] px-3`}
        />
      </label>
      <label className={LABEL}>
        Which answers point there?
        <textarea rows={3} value={a.evidence} onChange={(e) => set({ evidence: e.target.value })} className={TEXTAREA} />
      </label>
      <Button size="lg" className="self-start" disabled={!a.diagnosis.trim()} onClick={onNext}>
        Continue to reflection
      </Button>
    </GlassPanel>
  )
}

export function ReflectionForm({ finish, onNext, className = '' }: Props) {
  const [a, set] = useAnswers()
  return (
    <GlassPanel as="section" className={`flex animate-rise flex-col gap-[18px] p-8 ${className}`}>
      <Heading finish={finish} step="Step 2 · Reflection">
        Three quick questions
      </Heading>
      <label className={LABEL}>
        1. What went well?
        <textarea rows={2} value={a.well} onChange={(e) => set({ well: e.target.value })} className={TEXTAREA} />
      </label>
      <label className={LABEL}>
        2. What would you ask differently?
        <textarea rows={2} value={a.differently} onChange={(e) => set({ differently: e.target.value })} className={TEXTAREA} />
      </label>
      <fieldset className="m-0 border-0 p-0">
        <legend className="mb-2 px-0.5 text-[14px] font-normal">{finish ? '3. How confident are you in your diagnosis?' : '3. How confident are you?'}</legend>
        <div className="flex gap-2">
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
      <Button size="lg" className="self-start" onClick={onNext}>
        {finish ? 'See my feedback →' : 'See my feedback'}
      </Button>
    </GlassPanel>
  )
}
