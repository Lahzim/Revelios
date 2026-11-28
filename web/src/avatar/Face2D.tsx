// 2D fallback face (SVG). Used while the 3D model loads, when WebGL is missing,
// or when mode="2d". Same inputs as the 3D avatar: mood + mouth opening.

import type { AvatarMood } from './moods'

interface Face2DProps {
  mood: AvatarMood
  mouth: number // 0–1
  skin: string
  hair: string
}

// Per mood: brow tilt (+ = worried/raised inner ends), mouth curve (+ = smile), eye openness.
const SHAPES: Record<AvatarMood, { brow: number; curve: number; eye: number }> = {
  neutral: { brow: 0, curve: 0, eye: 1 },
  worried: { brow: 4, curve: -2, eye: 1 },
  anxious: { brow: 5, curve: -2, eye: 0.95 },
  astonished: { brow: 7, curve: 0, eye: 1.25 },
  sad: { brow: 4, curve: -4, eye: 0.85 },
  uncomfortable: { brow: 2, curve: -2, eye: 0.9 },
  pain: { brow: -3, curve: -3, eye: 0.7 },
  frustrated: { brow: -4, curve: -3, eye: 0.85 },
  confused: { brow: 2, curve: -1, eye: 1 },
  relieved: { brow: 1, curve: 4, eye: 0.95 },
  happy: { brow: -1, curve: 6, eye: 0.95 },
  embarrassed: { brow: 2, curve: 1, eye: 0.85 },
  tired: { brow: 1, curve: -1, eye: 0.55 },
  thinking: { brow: 1, curve: -1, eye: 0.95 },
}

export function Face2D({ mood, mouth, skin, hair }: Face2DProps) {
  const s = SHAPES[mood]
  const open = Math.max(0, Math.min(1, mouth)) * 14
  const eyeRy = 5 * s.eye
  return (
    <svg viewBox="0 0 200 220" role="img" aria-label={`Patient, ${mood}`} className="h-full w-full">
      <ellipse cx="100" cy="112" rx="70" ry="86" fill={skin} />
      <path d="M30 100 Q30 20 100 22 Q170 20 170 100 Q150 55 100 52 Q50 55 30 100Z" fill={hair} />
      <g fill="#2b2b2b">
        <ellipse cx="72" cy="105" rx="6" ry={eyeRy} />
        <ellipse cx="128" cy="105" rx="6" ry={eyeRy} />
      </g>
      <g stroke="#3b2a20" strokeWidth="4" strokeLinecap="round">
        <line x1="58" y1={88 + s.brow * 0.2} x2="84" y2={88 - s.brow} />
        <line x1="116" y1={88 - s.brow} x2="142" y2={88 + s.brow * 0.2} />
      </g>
      <path
        d={`M78 160 Q100 ${160 + s.curve} 122 160 Q100 ${160 + s.curve + open} 78 160Z`}
        fill={open > 1 ? '#7a2e2e' : 'none'}
        stroke="#7a3b3b"
        strokeWidth="3"
        strokeLinejoin="round"
      />
    </svg>
  )
}
