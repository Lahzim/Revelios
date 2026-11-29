// Header logo, links to Home. `inactive` during an interview: leaving the page would end the call.
export default function Logo({ inactive = false, className = 'h-9' }: { inactive?: boolean; className?: string }) {
  const image = <img src="/revelios-logo.svg" alt="Revelios" className={`block w-auto ${className}`} />
  if (inactive) return <span className="inline-flex min-h-11 items-center">{image}</span>
  return (
    <a href="#/" aria-label="Revelios, back to home" onClick={() => window.scrollTo(0, 0)} className="inline-flex min-h-11 items-center">
      {image}
    </a>
  )
}
