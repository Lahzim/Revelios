interface Props {
  bars?: number[] // bar heights in px (the max height when `level` is set)
  level?: number // 0-1: bars scale to this level with no CSS animation (connect audioLevel here)
  color?: string
  height?: number // container height, defaults to the tallest bar
  gap?: number
  className?: string
}

const DEFAULT_BARS = [24, 14, 28, 10, 22, 16] // Practise room

// Delays from the designs: nth-child(2n) .15s, nth-child(3n) .3s (3n wins, it comes later in the CSS).
const delay = (i: number) => ((i + 1) % 3 === 0 ? '.3s' : (i + 1) % 2 === 0 ? '.15s' : undefined)

export default function Waveform({ bars = DEFAULT_BARS, level, color = '#533afd', height, gap = 4, className = '' }: Props) {
  const live = level !== undefined
  const l = live ? Math.min(1, Math.max(0.15, level)) : 1 // floor so bars never vanish
  return (
    <div aria-hidden="true" className={`flex items-end ${className}`} style={{ gap, height: height ?? Math.max(...bars) }}>
      {bars.map((h, i) => (
        <span
          key={i}
          className={live ? 'transition-[height] duration-75' : 'origin-bottom animate-bar'}
          style={{ flex: 'none', width: 3, height: h * l, borderRadius: 2, background: color, animationDelay: live ? undefined : delay(i) }}
        />
      ))}
    </div>
  )
}
