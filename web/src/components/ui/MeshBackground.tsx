import { useId } from 'react'

export interface MeshBlob {
  cx: number
  cy: number
  r: number
  fill: string
  opacity?: number
  drift?: 1 | 2 | 3 // none = static blob
  dur?: number // seconds, overrides the drift default
}

export interface MeshProps {
  blobs: MeshBlob[]
  viewH: number // viewBox height (width is always 1440)
  blur: number // feGaussianBlur stdDeviation
  full?: boolean // cover the whole parent (inset 0) instead of a top band viewH px tall
  opacity?: number // whole group
  fade?: { top: number; to: string } // 200px gradient into the page colour
}

// Animated blurred blobs. Parent must be `relative overflow-hidden`; content after it should be `relative`.
export default function MeshBackground({ blobs, viewH, blur, full, opacity, fade }: MeshProps) {
  const id = 'mesh' + useId().replace(/[^a-zA-Z0-9]/g, '')
  return (
    <>
      <svg
        aria-hidden="true"
        viewBox={`0 0 1440 ${viewH}`}
        preserveAspectRatio="xMidYMid slice"
        className={full ? 'absolute inset-0 h-full w-full' : 'absolute top-0 left-0 w-full'}
        style={full ? undefined : { height: viewH }}
      >
        <defs>
          <filter id={id} x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation={blur} />
          </filter>
        </defs>
        <g filter={`url(#${id})`} opacity={opacity}>
          {blobs.map((b, i) => (
            <circle
              key={i}
              cx={b.cx}
              cy={b.cy}
              r={b.r}
              fill={b.fill}
              opacity={b.opacity}
              className={b.drift ? `animate-drift${b.drift}` : undefined}
              style={
                b.drift
                  ? { transformBox: 'fill-box', transformOrigin: 'center', animationDuration: b.dur ? `${b.dur}s` : undefined }
                  : undefined
              }
            />
          ))}
        </g>
      </svg>
      {fade && (
        <div
          aria-hidden="true"
          className="absolute right-0 left-0 h-[200px]"
          style={{ top: fade.top, background: `linear-gradient(rgba(255,255,255,0), ${fade.to})` }}
        />
      )}
    </>
  )
}

// Tailwind only sees full class names, so list them for the dynamic `animate-drift${n}` above:
// animate-drift1 animate-drift2 animate-drift3

// One preset per design file, copied from design-ref. Usage: <MeshBackground {...MESH.home} />
const SOFT = '#f6f9fc'
export const MESH = {
  home: {
    viewH: 560, blur: 70, opacity: 0.9, fade: { top: 380, to: '#ffffff' },
    blobs: [
      { cx: 180, cy: 80, r: 240, fill: '#f5e9d4', drift: 1, dur: 18 },
      { cx: 620, cy: 40, r: 230, fill: '#f96bee', opacity: 0.55, drift: 2, dur: 22 },
      { cx: 980, cy: 120, r: 260, fill: '#665efd', opacity: 0.75, drift: 3, dur: 26 },
      { cx: 1320, cy: 40, r: 220, fill: '#ea2261', opacity: 0.45, drift: 1, dur: 18 },
      { cx: 420, cy: 260, r: 180, fill: '#b9b9f9', opacity: 0.7, drift: 2, dur: 22 },
    ],
  },
  login: {
    viewH: 900, blur: 90, full: true,
    blobs: [
      { cx: 260, cy: 160, r: 280, fill: '#f5e9d4', drift: 1 },
      { cx: 1160, cy: 200, r: 280, fill: '#b9b9f9', drift: 2 },
      { cx: 980, cy: 780, r: 240, fill: '#665efd', opacity: 0.4, drift: 1 },
      { cx: 420, cy: 760, r: 200, fill: '#f96bee', opacity: 0.3, drift: 2 },
    ],
  },
  profile: {
    viewH: 520, blur: 80, fade: { top: 320, to: SOFT },
    blobs: [
      { cx: 200, cy: 60, r: 240, fill: '#f5e9d4', drift: 1 },
      { cx: 760, cy: 30, r: 240, fill: '#b9b9f9', drift: 2 },
      { cx: 1260, cy: 80, r: 240, fill: '#665efd', opacity: 0.55, drift: 1 },
    ],
  },
  choose: {
    viewH: 960, blur: 90, full: true,
    blobs: [
      { cx: 240, cy: 80, r: 260, fill: '#f5e9d4', drift: 1 },
      { cx: 1180, cy: 120, r: 260, fill: '#b9b9f9', drift: 2 },
      { cx: 720, cy: 820, r: 300, fill: '#665efd', opacity: 0.3, drift: 1 },
    ],
  },
  practise: {
    viewH: 900, blur: 90, full: true,
    blobs: [
      { cx: 300, cy: 120, r: 260, fill: '#f5e9d4', drift: 1 },
      { cx: 760, cy: 420, r: 280, fill: '#b9b9f9', opacity: 0.8, drift: 2 },
      { cx: 1220, cy: 160, r: 240, fill: '#f96bee', opacity: 0.35, drift: 1 },
      { cx: 1100, cy: 760, r: 220, fill: '#665efd', opacity: 0.35, drift: 2 },
    ],
  },
  finish: {
    viewH: 520, blur: 80,
    blobs: [
      { cx: 220, cy: 60, r: 240, fill: '#f5e9d4', drift: 1 },
      { cx: 1100, cy: 40, r: 260, fill: '#b9b9f9', drift: 2 },
      { cx: 1380, cy: 140, r: 200, fill: '#ea2261', opacity: 0.3, drift: 1 },
    ],
  },
  feedback: {
    viewH: 520, blur: 80, fade: { top: 320, to: SOFT },
    blobs: [
      { cx: 220, cy: 60, r: 240, fill: '#f5e9d4', drift: 1 },
      { cx: 720, cy: 40, r: 240, fill: '#b9b9f9', drift: 2 },
      { cx: 1180, cy: 90, r: 250, fill: '#665efd', opacity: 0.6, drift: 1 },
      { cx: 1400, cy: 20, r: 180, fill: '#ea2261', opacity: 0.35, drift: 2 },
    ],
  },
  supervisor: {
    viewH: 400, blur: 80,
    blobs: [
      { cx: 900, cy: 20, r: 260, fill: '#b9b9f9', drift: 1, dur: 22 },
      { cx: 1300, cy: 60, r: 200, fill: '#f5e9d4' },
    ],
  },
  create: {
    viewH: 420, blur: 80,
    blobs: [
      { cx: 260, cy: 40, r: 240, fill: '#f5e9d4', drift: 1, dur: 22 },
      { cx: 1100, cy: 40, r: 260, fill: '#b9b9f9' },
    ],
  },
} satisfies Record<string, MeshProps>
