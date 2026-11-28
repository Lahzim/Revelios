import type { MouseEvent } from 'react'
import { navigate, type Route } from '../../app/router'

const ITEM = 'flex min-h-11 items-center gap-3 rounded-[10px] px-3 text-[15px] font-normal whitespace-nowrap no-underline'

// Real links (hash), routed through navigate() so the page also scrolls to the top.
const go = (to: Route) => (e: MouseEvent) => {
  e.preventDefault()
  navigate(to)
}

// D-Supervisor side menu: 236px with labels, or 68px icons only.
export default function SideRail({ open, onToggle }: { open: boolean; onToggle: () => void }) {
  return (
    <nav
      aria-label="Supervisor"
      className="glass relative my-4 ml-4 box-border flex flex-none flex-col gap-1.5 overflow-hidden rounded-panel px-3 py-4 transition-[width] duration-300 ease-smooth"
      style={{ width: open ? 236 : 68 }}
    >
      <div className="flex min-h-11 items-center justify-between gap-2 px-1.5">
        {open && <span className="text-lg font-medium tracking-[-0.4px] whitespace-nowrap">Revelios</span>}
        <button
          type="button"
          onClick={onToggle}
          aria-label={open ? 'Collapse menu' : 'Expand menu'}
          aria-expanded={open}
          className="flex size-10 flex-none cursor-pointer items-center justify-center rounded-[10px] border border-hairline bg-white"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="#0d253d" strokeWidth="1.8" strokeLinecap="round">
            <rect x="3" y="4" width="18" height="16" rx="2" />
            <path d="M9 4v16" />
          </svg>
        </button>
      </div>
      <a href="#supervisor" onClick={go('supervisor')} title="My students" aria-current="page" className={`${ITEM} bg-pale-soft text-primary-press`}>
        <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="flex-none">
          <circle cx="9" cy="8" r="3.5" />
          <path d="M2 20c1-4 3.5-6 7-6s6 2 7 6M16 4a3.5 3.5 0 0 1 0 7M18 14c2 .5 3.5 2.5 4 6" />
        </svg>
        {open ? <span>My students</span> : <span className="sr-only">My students</span>}
      </a>
      <a href="#create" onClick={go('create')} title="Create a patient" className={`${ITEM} bg-primary text-white hover:text-white`}>
        <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="flex-none">
          <path d="M12 5v14M5 12h14" />
        </svg>
        {open ? <span>Create a patient</span> : <span className="sr-only">Create a patient</span>}
      </a>
    </nav>
  )
}
