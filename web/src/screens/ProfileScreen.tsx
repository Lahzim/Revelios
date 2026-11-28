import { useState } from 'react'
import Button from '../components/ui/Button'
import GlassPanel from '../components/ui/GlassPanel'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import Stepper from '../components/ui/Stepper'
import { STUDENT } from '../mock/session'

// Rebuilt from web/design-ref/D-Profile.dc.html. State is local to this screen (not saved yet).

const YEARS = [1, 2, 3, 4, 5, 6]
const FIELD = 'min-h-11 box-border rounded-input border border-hairline-input bg-white text-[15px] text-ink'

export default function ProfileScreen() {
  const [year, setYear] = useState(STUDENT.year)
  const [share, setShare] = useState(true)
  return (
    <div className="relative min-h-screen overflow-hidden bg-canvas-soft">
      <MeshBackground {...MESH.profile} />
      <header className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center justify-between gap-6 px-6 py-5">
        <span className="text-xl font-medium tracking-[-0.4px]">Revelios</span>
        <Stepper active={0} className="max-w-[560px] flex-[1_1_480px]" />
        <span className="text-sm text-ink-secondary tabular-nums">Step 1 of 4</span>
      </header>
      <main className="relative mx-auto box-border flex max-w-[620px] flex-col gap-6 px-6 py-12">
        <div className="flex animate-rise flex-col gap-2">
          <h1 className="m-0 text-5xl leading-[1.1] font-light tracking-[-0.96px]">Your practice profile</h1>
          <p className="m-0 text-[17px] text-ink-secondary">
            Thirty seconds. Your supervisor uses it to follow your sessions. Nothing here is graded.
          </p>
        </div>
        <GlassPanel as="form" onSubmit={(e) => e.preventDefault()} className="flex animate-rise flex-col gap-5 p-8 [animation-delay:.1s]">
          <div className="grid grid-cols-2 gap-3.5">
            <label className="flex flex-col gap-1.5 text-sm font-normal">
              First name
              <input type="text" defaultValue={STUDENT.name} className={`${FIELD} px-3`} />
            </label>
            <label className="flex flex-col gap-1.5 text-sm font-normal">
              Last name
              <input type="text" placeholder="Last name" className={`${FIELD} px-3`} />
            </label>
          </div>
          <fieldset className="m-0 border-0 p-0">
            <legend className="mb-2.5 text-sm font-normal">Year of study</legend>
            <div className="flex flex-wrap gap-2">
              {YEARS.map((n) => (
                <button
                  key={n}
                  type="button"
                  aria-pressed={n === year}
                  onClick={() => setYear(n)}
                  className={`min-h-10 cursor-pointer rounded-full border px-4 text-sm font-normal tabular-nums transition-[background-color,color,border-color] duration-200 ${n === year ? 'border-primary bg-primary text-white' : 'border-hairline bg-white text-ink'}`}
                >
                  Year {n}
                </button>
              ))}
            </div>
          </fieldset>
          <label className="flex flex-col gap-1.5 text-sm font-normal">
            Supervising physician
            <select className={`${FIELD} px-2.5`}>
              <option>[Supervisor name] · Internal medicine</option>
              <option>No supervisor yet</option>
            </select>
          </label>
          <button
            type="button"
            aria-pressed={share}
            onClick={() => setShare(!share)}
            className="flex min-h-[60px] cursor-pointer items-center justify-between gap-4 rounded-card border border-hairline bg-white px-4 text-left text-ink"
          >
            <span className="flex flex-col gap-0.5">
              <span className="text-[15px] font-normal">Share sessions with my supervisor</span>
              <span className="text-[13px] text-ink-mute">Transcript, audio and feedback · change any time</span>
            </span>
            <span
              aria-hidden="true"
              className={`box-border h-[26px] w-11 flex-none rounded-full p-[3px] transition-colors duration-200 ${share ? 'bg-primary' : 'bg-hairline-input'}`}
            >
              <span
                className={`block size-5 rounded-full bg-white shadow-knob transition-[translate] duration-200 ease-smooth ${share ? 'translate-x-[18px]' : 'translate-x-0'}`}
              />
            </span>
          </button>
          <Button size="lg" to="choose">
            Choose my first patient <span aria-hidden="true">→</span>
          </Button>
        </GlassPanel>
      </main>
    </div>
  )
}
