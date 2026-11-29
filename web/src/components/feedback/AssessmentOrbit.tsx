import { useId } from 'react'

const nodes = Array.from({ length: 10 }, (_, index) => {
  const angle = index * Math.PI / 5 - Math.PI / 2
  return { x: 110 + Math.cos(angle) * 84, y: 110 + Math.sin(angle) * 84 }
})

const bars = [[18, 0], [32, 140], [44, 280], [26, 420], [48, 180], [34, 320], [20, 80]]

export default function AssessmentOrbit({ label }: { label: string }) {
  const id = useId()
  const sweep = `${id}-sweep`
  const calibration = `${id}-calibration`

  return <div className="assessment-orbit" aria-hidden="true">
    <div className="assessment-orbit-aura" />
    <svg viewBox="0 0 220 220" className="assessment-orbit-dial">
      <defs>
        <linearGradient id={sweep} x1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="var(--loading-primary)" stopOpacity=".95" />
          <stop offset="60%" stopColor="var(--loading-glow)" stopOpacity=".45" />
          <stop offset="100%" stopColor="var(--loading-primary)" stopOpacity="0" />
        </linearGradient>
        <linearGradient id={calibration} x1="100%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="var(--loading-periwinkle)" stopOpacity=".9" />
          <stop offset="100%" stopColor="var(--loading-primary)" stopOpacity=".08" />
        </linearGradient>
      </defs>
      <circle className="assessment-orbit-pulse" cx="110" cy="110" r="66" fill="none" stroke="var(--loading-primary)" />
      <circle cx="110" cy="110" r="98" fill="none" stroke="var(--loading-border)" strokeDasharray="2 6" />
      <circle cx="110" cy="110" r="84" fill="none" stroke="var(--loading-border)" />
      <circle cx="110" cy="110" r="66" fill="var(--loading-surface)" stroke="var(--loading-border)" />
      <g className="assessment-orbit-sweep">
        <circle cx="110" cy="110" r="98" fill="none" stroke={`url(#${sweep})`} strokeWidth="2.2" strokeLinecap="round" strokeDasharray="135 480" />
        <circle cx="110" cy="12" r="3.2" fill="var(--loading-primary)" />
      </g>
      <g className="assessment-orbit-calibration">
        <circle cx="110" cy="110" r="74" fill="none" stroke={`url(#${calibration})`} strokeWidth="1.6" strokeLinecap="round" strokeDasharray="88 380" />
      </g>
      {nodes.map(({ x, y }, index) => <circle key={index} cx={x} cy={y} r="2.5" fill="var(--loading-periwinkle)" />)}
    </svg>
    <div className="assessment-orbit-core">
      <div className="assessment-orbit-wave">
        {bars.map(([height, delay], index) => <span key={index} style={{ height, animationDelay: `${delay}ms` }} />)}
      </div>
      <span>{label}</span>
    </div>
  </div>
}
