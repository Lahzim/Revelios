import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import './ui.css'

const HOLD_MS = 1000 // same as the fill transition in ui.css
const isKey = (key: string) => key === ' ' || key === 'Enter'

interface Props {
  onConfirm: () => void
  children: ReactNode
  disabled?: boolean
  filled?: boolean // confirmed: the fill stays and holding does nothing
}

// Press and hold for one second (pointer, Space or Enter). The timer is JS, so it also holds without animations.
export default function HoldToConfirm({ onConfirm, children, disabled = false, filled = false }: Props) {
  const hint = useId()
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const [holding, setHolding] = useState(false)
  // aria-disabled, not disabled, so the button keeps focus once the action has started.
  const off = disabled || filled

  const cancel = () => {
    clearTimeout(timer.current)
    setHolding(false)
  }
  const start = () => {
    if (off) return
    clearTimeout(timer.current)
    setHolding(true)
    timer.current = setTimeout(() => {
      setHolding(false)
      onConfirm()
    }, HOLD_MS)
  }
  useEffect(() => cancel, [off])

  const label = <span className="hold-label">{holding ? 'Keep holding…' : children}</span>
  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        className="hold"
        data-holding={holding || undefined}
        data-filled={filled || undefined}
        aria-disabled={off || undefined}
        aria-busy={holding}
        aria-describedby={filled ? undefined : hint}
        onPointerDown={(e) => { if (e.button === 0) start() }}
        onPointerUp={cancel}
        onPointerLeave={cancel}
        onPointerCancel={cancel}
        onContextMenu={(e) => e.preventDefault()} // a long press on a phone would open the menu and cancel the hold
        onKeyDown={(e) => {
          if (!isKey(e.key)) return
          e.preventDefault()
          if (!e.repeat) start()
        }}
        onKeyUp={(e) => { if (isKey(e.key)) cancel() }}
        onBlur={cancel}
      >
        {label}
        {/* The same label in white, revealed by the fill, so the text stays readable at every point. */}
        <span aria-hidden="true" className="hold-fill">{label}</span>
      </button>
      {!filled && <span id={hint} className="text-[13px] text-ink-secondary">Press and hold for one second</span>}
    </div>
  )
}
