import { useEffect, useRef, useState, type ReactNode } from 'react'

// Inline confirmation ("Sent to Lena ✓") that fades in, holds, fades out. The live region always exists
// so screen readers announce the text when it appears.
export default function Toast({ show, children, className = '' }: { show: boolean; children: ReactNode; className?: string }) {
  return (
    <span role="status" className={className}>
      {show && <span className="inline-block animate-toast text-sm text-primary-deep">{children}</span>}
    </span>
  )
}

// [shown, flash]: flash() shows the toast for `ms` (matches the 2.2s animation), restarting if called again.
export function useToast(ms = 2200): [boolean, () => void] {
  const [shown, setShown] = useState(false)
  const t = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(t.current), [])
  const flash = () => {
    window.clearTimeout(t.current)
    setShown(true)
    t.current = window.setTimeout(() => setShown(false), ms)
  }
  return [shown, flash]
}
