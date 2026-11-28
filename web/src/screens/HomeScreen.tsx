import { useState } from 'react'
import Button from '../components/ui/Button'
import GlassPanel from '../components/ui/GlassPanel'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import Waveform from '../components/ui/Waveform'
import { KLAUS_LINE } from '../mock/patient'
import { SECTIONS_TOTAL } from '../mock/supervisor'

// Rebuilt from web/design-ref/D-Home.dc.html.

type Tab = 'practise' | 'assess' | 'reflect'
const TABS: [Tab, string][] = [
  ['practise', 'Practise'],
  ['assess', 'Assess'],
  ['reflect', 'Reflect'],
]

// Words fade in .12s apart, with an extra .1s pause after "chest." (design delays .2 … .68, .9 … 1.62).
const QUOTE = 'A tightness in my chest. Mostly on the stairs at the depot.”'.split(' ')
const wordDelay = (i: number) => `${(0.2 + i * 0.12 + (i >= 5 ? 0.1 : 0)).toFixed(2)}s`

const STEPS = [
  ['01', 'Practise with AI patients', 'Speak — the patient answers.'],
  ['02', 'Assess', 'Evidence-based feedback.'],
  ['03', 'Reflect', 'Three questions, then progress.'],
]

function PractisePanel() {
  return (
    <div className="flex flex-col gap-[18px]">
      <div className="flex justify-between text-[13px] text-ink-mute">
        <span>{KLAUS_LINE}</span>
        <span className="tabular-nums">00:19</span>
      </div>
      <div className="flex items-center gap-4">
        <div aria-hidden="true" className="size-16 flex-none rounded-full bg-linear-135 from-pale to-canvas-cream" />
        <Waveform bars={[26, 16, 28, 12, 22, 18, 26, 10]} gap={3} />
      </div>
      <p className="m-0 text-[22px] leading-[1.35] font-light tracking-[-0.22px]">
        “
        {QUOTE.map((w, i) => (
          <span key={i}>
            {i > 0 && ' '}
            <span className="inline-block animate-word" style={{ animationDelay: wordDelay(i) }}>
              {w}
            </span>
          </span>
        ))}
      </p>
      <div className="flex flex-col gap-2 border-t border-hairline pt-3.5 text-sm">
        <div className="sweep -mx-2 flex justify-between rounded-input px-2 py-1.5">
          <span className="font-normal">Presenting complaint</span>
          <span className="font-normal text-primary-deep">filled · partial</span>
        </div>
        <div className="flex justify-between text-ink-mute">
          <span>Past medical history</span>
          <span>not asked yet</span>
        </div>
      </div>
    </div>
  )
}

function AssessPanel() {
  return (
    <div className="flex flex-col gap-4">
      <span className="text-[13px] text-ink-mute">Feedback · with evidence</span>
      <div className="flex animate-rise flex-col gap-1 rounded-card bg-canvas-soft p-3.5">
        <span className="text-[15px] font-normal">Covered · presenting complaint</span>
        <span className="text-sm text-ink-secondary">“A tightness in my chest…” · turn 4</span>
      </div>
      <div className="flex animate-rise flex-col gap-1 rounded-card bg-canvas-cream p-3.5 [animation-delay:.1s]">
        <span className="text-[15px] font-normal">Needs review · smoking</span>
        <span className="text-sm text-ink-secondary">“Now and then.” — ask for the amount next time</span>
      </div>
      <div className="animate-rise rounded-card border border-dashed border-hairline-input p-3.5 text-sm text-ink-secondary [animation-delay:.2s]">
        Missed topics appear after the session — from the case file.
      </div>
    </div>
  )
}

function ReflectPanel() {
  return (
    <div className="flex flex-col gap-[18px]">
      <span className="text-[13px] text-ink-mute">Progress with Klaus</span>
      <div className="flex items-baseline gap-2">
        <span className="text-[56px] font-light tracking-[-1.4px] tabular-nums">2</span>
        <span className="text-xl font-light text-ink-mute">of {SECTIONS_TOTAL} history sections explored</span>
      </div>
      <svg viewBox="0 0 480 60" role="img" aria-label="Sections explored over sessions" className="h-[60px] w-full">
        <path
          className="draw"
          d="M0 52 C 80 50, 120 44, 160 40 S 260 30, 320 22 S 420 10, 480 6"
          fill="none"
          stroke="var(--color-primary)"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
      </svg>
      <span className="text-sm text-ink-secondary">Three reflection questions after every patient keep the loop honest.</span>
    </div>
  )
}

export default function HomeScreen() {
  const [tab, setTab] = useState<Tab>('practise')
  return (
    <div className="relative min-h-screen overflow-hidden bg-canvas">
      <MeshBackground {...MESH.home} />
      <header className="relative mx-auto box-border flex max-w-[1200px] items-center justify-between gap-4 px-6 py-5">
        <span className="text-xl font-medium tracking-[-0.4px]">Revelios</span>
        <nav className="flex items-center gap-2">
          <a href="#login" className="flex min-h-11 items-center px-4 text-[15px] font-normal text-ink no-underline">
            Sign in
          </a>
          <Button variant="dark" to="login" className="px-[18px]!">
            Get started
          </Button>
        </nav>
      </header>

      <main className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center gap-12 px-6 pt-10 pb-12">
        <section className="flex min-w-0 flex-[1_1_440px] flex-col gap-6">
          <span className="animate-rise self-start rounded-full bg-white/70 px-2.5 py-1 text-[13px] font-normal text-primary-deep">
            History-taking practice · voice patients
          </span>
          <h1 className="m-0 animate-rise text-[56px] leading-[1.03] font-light tracking-[-1.4px] [animation-delay:.08s]">
            Practise the conversation before the real one.
          </h1>
          <p className="m-0 max-w-[480px] animate-rise text-lg leading-normal text-ink-secondary [animation-delay:.16s]">
            An AI patient who only tells the truth when you ask well. Feedback with the exact quotes. Your supervisor follows
            along.
          </p>
          <div className="flex animate-rise flex-wrap gap-3 [animation-delay:.24s]">
            <Button size="lg" to="login">
              Start practising <span aria-hidden="true">→</span>
            </Button>
            <Button size="lg" variant="secondary" to="practise">
              See a session
            </Button>
          </div>
        </section>

        <section aria-label="Product tour" className="min-w-0 flex-[1_1_520px] animate-rise [animation-delay:.2s]">
          <div
            role="tablist"
            aria-label="Tour steps"
            className="mb-3.5 inline-flex gap-1 rounded-full bg-white/72 p-1 shadow-soft backdrop-blur-[16px]"
          >
            {TABS.map(([id, label]) => (
              <button
                key={id}
                id={`tour-tab-${id}`}
                type="button"
                role="tab"
                aria-selected={tab === id}
                aria-controls="tour-panel"
                onClick={() => setTab(id)}
                className={`min-h-10 cursor-pointer rounded-full border-0 px-4 text-sm font-normal transition-[color,background-color,box-shadow] duration-200 ${tab === id ? 'bg-primary text-white' : 'bg-transparent text-ink-secondary'}`}
              >
                {label}
              </button>
            ))}
          </div>
          <GlassPanel
            id="tour-panel"
            role="tabpanel"
            aria-labelledby={`tour-tab-${tab}`}
            className="box-border min-h-[340px] p-6 transition-[translate,box-shadow] duration-250 ease-smooth [--glass-alpha:.78] hover:-translate-y-[3px] hover:shadow-lift"
          >
            {tab === 'practise' && <PractisePanel />}
            {tab === 'assess' && <AssessPanel />}
            {tab === 'reflect' && <ReflectPanel />}
          </GlassPanel>
        </section>
      </main>

      <section className="relative mx-auto box-border max-w-[1200px] px-6 pt-2 pb-10">
        <ol className="m-0 flex list-none flex-wrap border-t border-hairline p-0">
          {STEPS.map(([n, title, sub]) => (
            <li key={n} className="flex flex-[1_1_260px] flex-col gap-1 pt-5 pr-6">
              <span className="text-[13px] text-primary tabular-nums">{n}</span>
              <span className="text-lg">{title}</span>
              <span className="text-[15px] text-ink-mute">{sub}</span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
