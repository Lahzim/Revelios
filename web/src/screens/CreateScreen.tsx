import { useState, type MouseEvent } from 'react'
import { navigate } from '../app/router'
import Button from '../components/ui/Button'
import Logo from '../components/ui/Logo'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import Toast, { useToast } from '../components/ui/Toast'
import FolderPreview, { SEXES, type Sex } from '../components/supervisor/FolderPreview'
import HiddenFacts from '../components/supervisor/HiddenFacts'
import TraitSlider, { TRAITS } from '../components/supervisor/TraitSlider'

const LABEL = 'flex flex-col gap-1.5 text-sm font-normal'
const INPUT = 'box-border min-h-11 rounded-input border border-hairline-input bg-white px-3 text-[15px] text-ink'
const PANEL = 'glass m-0 flex animate-rise flex-col rounded-panel p-6'
const LEGEND = 'rounded-full bg-pale-soft px-2.5 py-1 text-xs font-normal text-primary-press'

const toSupervisor = (e: MouseEvent) => {
  e.preventDefault()
  navigate('supervisor')
}

// Rebuilt from web/design-ref/D-CreatePatient.dc.html. Mock only: Publish and Save draft store nothing.
export default function CreateScreen() {
  const [name, setName] = useState('')
  const [age, setAge] = useState('')
  const [job, setJob] = useState('')
  const [sex, setSex] = useState<Sex>('Male')
  const [traits, setTraits] = useState<Record<string, number>>(() => Object.fromEntries(TRAITS.map(([id, , , , v]) => [id, v])))
  const [checked, setChecked] = useState(false)
  const [published, flash] = useToast(2400)

  const missing = [!name.trim() && 'name', !checked && 'medical check'].filter(Boolean).join(', ')

  return (
    <div className="relative min-h-screen overflow-hidden leading-[normal]">
      <MeshBackground {...MESH.create} />
      <header className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center justify-between gap-4 px-6 py-5">
        <div className="flex items-center gap-4">
          <Logo />
          <a href="#supervisor" onClick={toSupervisor} className="flex min-h-11 items-center text-[15px] font-normal text-ink no-underline">
            ← My students
          </a>
        </div>
        <div className="flex items-center gap-2.5">
          <Toast show={published}>Published to your students ✓</Toast>
          <a
            href="#supervisor"
            onClick={toSupervisor}
            className="flex min-h-11 items-center rounded-full border border-primary bg-white px-[18px] text-[15px] font-normal text-primary no-underline"
          >
            Save draft
          </a>
          <div className="relative">
            <Button disabled={!!missing} onClick={flash}>
              Publish to my students
            </Button>
            <span role="status" className="absolute top-full right-0 mt-1 text-[13px] whitespace-nowrap text-ink-secondary">
              {missing && `Missing: ${missing}`}
            </span>
          </div>
        </div>
      </header>
      <main className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-start gap-8 p-6">
        <form onSubmit={(e) => e.preventDefault()} className="flex min-w-0 flex-[999_1_600px] flex-col gap-5">
          <div className="flex animate-rise flex-col gap-1.5">
            <h1 className="m-0 text-[48px] font-light tracking-[-0.96px]">Create a patient</h1>
            <p className="m-0 text-[17px] text-ink-secondary">What reception knows, how they talk, what they only reveal when asked well.</p>
          </div>

          <fieldset className={`${PANEL} gap-3.5`} style={{ animationDelay: '.06s' }}>
            <legend className={LEGEND}>A · Patient file — students see this</legend>
            <div className="grid grid-cols-2 gap-3">
              <label className={LABEL}>
                Name
                <input type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="Patient name" className={INPUT} />
              </label>
              <label className={LABEL}>
                Age
                <input
                  type="number"
                  min={0}
                  max={120}
                  value={age}
                  onChange={(e) => {
                    const v = e.target.value
                    if (Number(v) >= 0 && Number(v) <= 120) setAge(v)
                  }}
                  placeholder="58"
                  className={INPUT}
                />
              </label>
            </div>
            <fieldset className="m-0 border-0 p-0">
              <legend className="mb-2 text-sm font-normal">Sex</legend>
              <div className="flex gap-2">
                {SEXES.map((x) => {
                  const on = x === sex
                  return (
                    <button
                      key={x}
                      type="button"
                      aria-pressed={on}
                      onClick={() => setSex(x)}
                      className={`min-h-10 cursor-pointer rounded-full border px-4 text-sm font-normal transition-colors duration-200 ${
                        on ? 'border-primary bg-primary text-white' : 'border-hairline bg-white text-ink'
                      }`}
                    >
                      {x}
                    </button>
                  )
                })}
              </div>
            </fieldset>
            <div className="grid grid-cols-2 gap-3">
              <label className={LABEL}>
                Occupation
                <input type="text" value={job} onChange={(e) => setJob(e.target.value)} placeholder="e.g. truck driver" className={INPUT} />
              </label>
              <label className={LABEL}>
                Phone (fictional)
                <input type="text" placeholder="+49 89 0000 0000" className={INPUT} />
              </label>
            </div>
            <label className={LABEL}>
              Past appointments
              <input type="text" placeholder="Date · department" className={INPUT} />
            </label>
          </fieldset>

          <fieldset className={`${PANEL} gap-4`} style={{ animationDelay: '.12s' }}>
            <legend className={LEGEND}>B · Personality — how the patient talks</legend>
            <div className="grid grid-cols-2 gap-x-7 gap-y-[18px]">
              {TRAITS.map(([id, label, lo, hi]) => (
                <TraitSlider key={id} label={label} lo={lo} hi={hi} value={traits[id]} onChange={(v) => setTraits((t) => ({ ...t, [id]: v }))} />
              ))}
            </div>
          </fieldset>

          <HiddenFacts checked={checked} onChecked={setChecked} />
        </form>

        <aside className="flex max-w-[320px] flex-[1_1_280px] flex-col gap-3">
          <span className="text-[13px] font-normal text-ink-secondary">Live preview · what students see</span>
          <FolderPreview name={name} age={age} job={job} sex={sex} />
          <p className="m-0 text-[13px] text-ink-mute">The avatar is chosen from age and sex. Section C stays hidden and maps to P2’s case and persona files.</p>
        </aside>
      </main>
    </div>
  )
}
