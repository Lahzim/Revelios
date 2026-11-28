const DEFAULT_STEPS = ['Profile', 'Patient', 'Practise', 'Feedback']

interface Props {
  active: number // index of the current step
  steps?: string[]
  className?: string
}

// Horizontal progress: dotted line, filled dots for done/current, pulsing halo on the current step.
export default function Stepper({ active, steps = DEFAULT_STEPS, className = '' }: Props) {
  return (
    <nav aria-label="Progress" className={className}>
      <ol className="m-0 grid list-none p-0" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }}>
        {steps.map((label, i) => {
          const current = i === active
          const reached = i <= active
          return (
            <li key={label} aria-current={current ? 'step' : undefined} className="relative flex flex-col items-center gap-2">
              {i < steps.length - 1 && (
                <span aria-hidden="true" className="absolute top-[13px] left-1/2 w-full border-t-2 border-dotted border-hairline-input" />
              )}
              <span
                aria-hidden="true"
                className={`relative flex size-7 items-center justify-center rounded-full ${current ? 'animate-halo bg-[rgba(83,58,253,.14)]' : ''}`}
              >
                <span className={`box-border size-3.5 rounded-full border-2 ${reached ? 'border-primary bg-primary' : 'border-hairline-input bg-white'}`} />
              </span>
              <span className={`text-[13px] ${current ? 'font-normal text-ink' : 'font-light text-ink-mute'}`}>{label}</span>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
