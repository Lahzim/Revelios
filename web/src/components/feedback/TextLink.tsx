import type { ReactNode } from 'react'
import { navigate, type Route } from '../../app/router'

// Inline text link to a route. Goes through navigate() so the new screen starts at the top.
export default function TextLink({ to, children, className = '' }: { to: Route; children: ReactNode; className?: string }) {
  return (
    <a
      href={`#${to}`}
      onClick={(e) => {
        e.preventDefault()
        navigate(to)
      }}
      className={`font-normal no-underline ${className}`}
    >
      {children}
    </a>
  )
}
