// D-CreatePatient section B, verbatim: [id, label, low end, high end, default].
export const TRAITS = [
  ['talk', 'Talkativeness', 'few words', 'chatty', 40],
  ['anx', 'Anxiety', 'calm', 'anxious', 30],
  ['down', 'Downplaying', 'tells it straight', '“it’s nothing”', 85],
  ['lit', 'Health literacy', 'lay terms', 'knows the words', 35],
  ['trust', 'Baseline trust', 'guarded', 'open', 50],
] as const

const word = (v: number) => (v < 25 ? 'low' : v < 50 ? 'medium-low' : v < 75 ? 'medium-high' : 'high')

interface Props {
  label: string
  lo: string
  hi: string
  value: number
  onChange: (v: number) => void
}

export default function TraitSlider({ label, lo, hi, value, onChange }: Props) {
  return (
    <label className="flex flex-col gap-1.5 text-[15px] font-normal">
      <span className="flex items-baseline justify-between">
        {label}
        <span className="text-sm font-light text-primary-deep tabular-nums">
          {value} · {word(value)}
        </span>
      </span>
      <input
        type="range"
        min={0}
        max={100}
        step={5}
        value={value}
        aria-valuetext={`${value} · ${word(value)}`}
        onChange={(e) => onChange(Number(e.target.value))}
        className="min-h-7 w-full"
      />
      <span className="flex justify-between text-[13px] font-light text-ink-mute">
        <span>{lo}</span>
        <span>{hi}</span>
      </span>
    </label>
  )
}
