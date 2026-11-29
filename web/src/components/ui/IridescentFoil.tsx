import { useEffect, useRef, type PointerEvent, type ReactNode } from 'react'
import './ui.css'

const clamp = (n: number) => String(Math.min(0.92, Math.max(0.08, n)))

// Foil card that follows the pointer. Only CSS variables change, once per frame, so React never re-renders.
export default function IridescentFoil({ className = '', children }: { className?: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  const frame = useRef(0)
  const set = (x: string, y: string) => {
    cancelAnimationFrame(frame.current)
    frame.current = requestAnimationFrame(() => {
      box.current?.style.setProperty('--fx', x)
      box.current?.style.setProperty('--fy', y)
    })
  }
  useEffect(() => () => cancelAnimationFrame(frame.current), [])
  const move = (e: PointerEvent<HTMLDivElement>) => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const r = e.currentTarget.getBoundingClientRect()
    set(clamp((e.clientX - r.left) / r.width), clamp((e.clientY - r.top) / r.height))
  }
  return (
    <div ref={box} className={`foil ${className}`} onPointerMove={move} onPointerLeave={() => set('0.5', '0.5')}>
      <div className="relative h-full">{children}</div>
    </div>
  )
}
