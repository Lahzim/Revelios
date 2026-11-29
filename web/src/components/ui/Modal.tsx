import { useLayoutEffect, useRef, type ReactNode } from 'react'
import './ui.css'

interface Props {
  open: boolean
  onClose: () => void
  labelledBy: string // id of the heading inside children
  className?: string // e.g. max-w-[480px]
  children: ReactNode
}

// Native <dialog>: the browser handles Esc, the focus trap and returning focus on close.
export default function Modal({ open, onClose, labelledBy, className = '', children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const pressed = useRef(false)

  useLayoutEffect(() => {
    const dialog = ref.current
    if (!open || !dialog) return
    dialog.showModal()
    return () => dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      aria-labelledby={labelledBy}
      className={`modal glass [--glass-alpha:.92] ${className}`}
      // Only a close the user made (Esc): closing from the parent fires this too, with open already false.
      onClose={() => { if (open && !ref.current?.open) onClose() }}
      // A press that starts inside and ends on the backdrop (selecting text) must not close it.
      onPointerDown={(e) => { pressed.current = e.target === ref.current }}
      onClick={(e) => { if (pressed.current && e.target === ref.current) onClose() }}
    >
      {open && (
        <div className="relative">
          {children}
          {/* Last in the DOM, so focus starts on the content. */}
          <button type="button" aria-label="Close" onClick={onClose} className="absolute top-3 right-3 size-11 cursor-pointer rounded-full border-0 bg-transparent text-[22px] text-ink-secondary">
            ×
          </button>
        </div>
      )}
    </dialog>
  )
}
