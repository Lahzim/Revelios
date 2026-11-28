import { useEffect, useState } from 'react'
import { preloadAvatar } from '../avatar'
import Button from '../components/ui/Button'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import PatientFolder from '../components/ui/PatientFolder'
import Stepper from '../components/ui/Stepper'
import { PATIENTS as PILE, localStudentId, saveSelection } from '../api/patients'

// Rebuilt from web/design-ref/D-ChoosePatient.dc.html.
export default function ChooseScreen() {
  const [selected, setSelected] = useState<string | null>(null)
  const [hovered, setHovered] = useState<string | null>(null)
  // Download the 3D patients while the student picks one, so Practise opens with the face ready.
  useEffect(() => PILE.forEach((p) => preloadAvatar({ age: Number(p.sub) || null }, p.id)), [])
  const n = PILE.length
  const si = PILE.findIndex((p) => p.id === selected)
  const chosen = PILE[si]
  const playable = !!chosen

  const pick = (mode: 'voice' | 'text') => {
    if (chosen) saveSelection({ persona: chosen.id, studentId: localStudentId(), accessToken: '', mode })
  }

  // Pile pose per folder, same maths as the design.
  const pose = (i: number, id: string, locked: boolean) => {
    const off = i - (n - 1) / 2
    let rot = off * 8, x = off * 200, y = Math.abs(off) * 20, s = 1, z = 10 + i
    if (selected) {
      if (id === selected) {
        rot = 0; x = 0; y = -50; s = 1.1; z = 50
      } else {
        const side = Math.sign(i - si) || 1
        x = side * (430 + Math.abs(i - si) * 60); rot = side * 12; y = 50; s = 0.86
      }
    } else if (hovered === id && !locked) {
      y -= 44; rot *= 0.3; s = 1.04; z = 40
    }
    return { transform: `translate(${x}px,${y}px) rotate(${rot}deg) scale(${s})`, zIndex: z }
  }

  const footer = !chosen
    ? 'Hover the pile, click a folder to open it.'
    : `${chosen.name}, ${chosen.sub} — ready when you are.`

  return (
    <main className="relative flex min-h-screen flex-col overflow-hidden">
      <MeshBackground {...MESH.choose} />
      <header className="relative mx-auto box-border flex w-full max-w-[1200px] flex-wrap items-center justify-between gap-6 px-6 py-5">
        <span className="text-xl font-medium tracking-[-0.4px]">Revelios</span>
        <Stepper active={1} className="max-w-[560px] flex-[1_1_480px]" />
        <Button variant="secondary" to="progress">My progress</Button>
      </header>
      <div className="relative mx-auto box-border flex w-full max-w-[1200px] flex-col gap-2 px-6 pt-6">
        <h1 className="m-0 text-[48px] font-light tracking-[-0.96px]">Who will you see today?</h1>
        <p className="m-0 text-[17px] text-ink-secondary">
          Open a folder to read the file. Symptoms aren’t written down yet — you find them out in the conversation.
        </p>
      </div>
      <div className="relative min-h-[560px] flex-1">
        {PILE.map((p, i) => (
          <div
            key={p.id}
            className="absolute bottom-9 left-1/2 -ml-[140px] transition-transform duration-[550ms] ease-smooth"
            style={pose(i, p.id, p.locked)}
          >
            <PatientFolder
              patient={p}
              open={p.id === selected}
              wrapperClassName="animate-deal"
              wrapperStyle={{ animationDelay: `${i * 0.08}s` }}
              onClick={() => {
                setSelected(selected === p.id ? null : p.id)
                setHovered(null)
              }}
              onMouseEnter={() => setHovered(p.id)}
              onMouseLeave={() => setHovered(null)}
            />
          </div>
        ))}
      </div>
      <div className="relative flex flex-wrap items-center justify-between gap-4 border-t border-hairline bg-white/75 px-12 py-[18px] backdrop-blur-[16px]">
        <p aria-live="polite" className="m-0 text-[15px] text-ink-secondary">
          {footer}
        </p>
        <div className="flex flex-wrap gap-2.5">
          <Button variant="secondary" className="min-h-[46px]!" onClick={() => setSelected(null)}>
            Back to the pile
          </Button>
          <Button variant="secondary" to="practise" disabled={!playable} onClick={() => pick('text')} className="min-h-[46px]!">
            Use text mode
          </Button>
          <Button to="practise" disabled={!playable} onClick={() => pick('voice')} className="min-h-[46px]! px-[22px]!">
            Call the patient in →
          </Button>
        </div>
      </div>
    </main>
  )
}
