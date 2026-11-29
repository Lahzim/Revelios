import { useEffect, useState } from 'react'
import { PATIENTS } from '../api/patients'
import { navigate } from '../app/router'
import HomeDialogs, { isSignedIn, type Dialog } from '../components/home/HomeDialogs'
import Button from '../components/ui/Button'
import GlassPanel from '../components/ui/GlassPanel'
import IridescentFoil from '../components/ui/IridescentFoil'
import Logo from '../components/ui/Logo'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import TactileButton from '../components/ui/TactileButton'
import Waveform from '../components/ui/Waveform'
import { KLAUS_LINE } from '../mock/patient'

// Built from web/design-ref/D2-Home.dc.html, with the texts of Saeb's review.

type Tab = 'practise' | 'assess' | 'reflect'
const TABS: [Tab, string][] = [
  ['practise', 'Practice'],
  ['assess', 'Assess'],
  ['reflect', 'Reflect'],
]

// Words fade in .12s apart, with an extra .1s pause after "chest." (design delays .2 … .68, .9 … 1.62).
const QUOTE = 'Coughing and sneezing for weeks.”'.split(' ')
const wordDelay = (i: number) => `${(0.2 + i * 0.12 + (i >= 5 ? 0.1 : 0)).toFixed(2)}s`

const MIC = 'M9 3h6v11a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3'
const STEPS = [
  ['01', 'Practice', 'Hold a full consultation with an AI patient who behaves like a real person.', MIC],
  ['02', 'Assess', 'See what you covered and what you missed, quoted from your conversation.', 'M2 5c3-1 7-1 10 1 3-2 7-2 10-1v14c-3-1-7-1-10 1-3-2-7-2-10-1zM12 6v14'],
  ['03', 'Reflect', 'Track your progress and learn from what you missed.', 'M9 21v-3a6 6 0 1 1 6 0v3zM9 18h6M10 9a2 2 0 0 1 4 0c0 1.5-2 2-2 3'],
]

function PractisePanel() {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex justify-between text-sm text-ink-secondary">
        <span>{KLAUS_LINE}</span>
        <span className="tabular-nums">00:19</span>
      </div>
      <div className="flex items-center gap-5">
        <img src="/patients/face-david.png" alt="David Miller, the patient avatar" className="size-[104px] flex-none rounded-full bg-pale-soft object-cover shadow-[0_0_0_4px_#fff,0_0_0_6px_#b9b9f9]" />
        <Waveform bars={[26, 16, 30, 12, 24, 18, 28, 10, 22, 14]} height={40} />
      </div>
      <p className="m-0 text-[25px] leading-[1.35] font-light tracking-[-0.25px]">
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
      <div className="flex flex-wrap items-center gap-3.5 border-t border-hairline pt-4">
        <div className="flex pr-2.5">
          {PATIENTS.map((p) => (
            <img key={p.id} src={p.photo} alt={`${p.name}, ${p.age}`} className="-mr-2.5 size-11 rounded-full bg-pale-soft object-cover shadow-[0_0_0_3px_#fff]" />
          ))}
        </div>
        <span className="text-[15px] text-ink-secondary">Four patients, four personalities</span>
      </div>
    </div>
  )
}

function Card({ title, sub, className }: { title: string; sub: string; className: string }) {
  return (
    <div className={`flex flex-col gap-1 rounded-card p-3.5 ${className}`}>
      <span className="text-[15px] font-normal">{title}</span>
      <span className="text-sm text-ink-secondary">{sub}</span>
    </div>
  )
}

function AssessPanel() {
  return (
    <div className="flex flex-col gap-3.5">
      <IridescentFoil className="min-h-32">
        <div className="flex min-h-32 items-center justify-between gap-4 px-[22px] py-[18px] text-white">
          <span className="flex flex-col gap-1">
            <span className="text-[13px]">Assessment agent · example</span>
            <span className="text-xl font-light">Good opening. One topic missed.</span>
          </span>
          <span className="flex items-baseline gap-1.5">
            <span className="text-[60px] leading-none font-light tracking-[-1.5px] tabular-nums">74</span>
            <span className="text-[15px]">/100</span>
          </span>
        </div>
      </IridescentFoil>
      <Card title="Covered · presenting complaint" sub="“A tightness in my chest…” · turn 4" className="bg-canvas-soft" />
      <Card title="How to improve · smoking" sub="Next time, ask how much he smokes" className="bg-[#fdf3e3]" />
      <Card title="Missed · past medical history" sub="You never asked. Try: “Have you had any health problems before?”" className="border-[1.5px] border-primary bg-white" />
      <p className="m-0 text-sm text-ink-secondary">After the session: a grade for each section, what went well, and your next steps.</p>
    </div>
  )
}

function ReflectPanel() {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline gap-2.5">
        <span className="text-[52px] leading-tight font-light tracking-[-1.3px] tabular-nums">+18</span>
        <span className="text-[17px] text-ink-secondary">points over your last 3 sessions</span>
      </div>
      <svg viewBox="0 0 480 50" role="img" aria-label="Score rising over three sessions" className="h-[50px] w-full">
        <path className="draw" d="M0 46C80 44 120 38 160 34S260 24 320 18 420 8 480 4" fill="none" stroke="var(--color-primary)" strokeWidth="2.5" strokeLinecap="round" />
      </svg>
      <div className="grid gap-2.5 sm:grid-cols-2">
        <Card title="Learn from what you missed" sub="Each missed topic comes with a better question." className="bg-canvas-soft" />
        <Card title="Get advice" sub="After each patient, note your diagnosis and what you'd ask differently, then compare it with your feedback." className="bg-canvas-soft" />
      </div>
      <div className="flex flex-col gap-2 rounded-card border border-hairline bg-white p-3.5 text-sm">
        <span className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-ink-secondary">
          Ask your supervisor
          <span className="rounded-full bg-canvas-soft px-2.5 py-0.5 text-xs">Coming soon</span>
        </span>
        <span className="self-start rounded-[12px_12px_12px_4px] bg-pale-soft px-3 py-2">How do I ask about smoking without sounding judgmental?</span>
        <span className="self-end rounded-[12px_12px_4px_12px] bg-brand-dark px-3 py-2 text-white">Ask it like any routine question, then ask how much.</span>
      </div>
    </div>
  )
}

const TOUR_PANELS = { practise: PractisePanel, assess: AssessPanel, reflect: ReflectPanel }

export default function HomeScreen() {
  const [tab, setTab] = useState<Tab>('practise')
  const [dialog, setDialog] = useState<Dialog | null>(null)
  const [paused, setPaused] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    if (paused || dialog) return
    const timer = window.setTimeout(() => {
      const index = TABS.findIndex(([id]) => id === tab)
      setTab(TABS[(index + 1) % TABS.length][0])
    }, 6000)
    return () => window.clearTimeout(timer)
  }, [tab, paused, dialog])
  const start = () => (isSignedIn() ? navigate('choose') : setDialog('quick'))
  return (
    <div className="relative min-h-screen overflow-hidden bg-white">
      <div aria-hidden="true" className="absolute inset-x-0 top-0 h-[900px] bg-linear-to-b from-[#efe9ff] to-white" />
      <MeshBackground {...MESH.home} viewH={900} fade={undefined} />
      <header className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center justify-between gap-x-4 gap-y-1 px-6 py-[18px]">
        <Logo />
        <nav aria-label="Main" className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={() => setDialog('road')} className="min-h-11 cursor-pointer border-0 bg-transparent px-2 text-[17px] font-normal text-ink sm:px-4">Get started</button>
          <button type="button" onClick={() => setDialog('signin')} className="min-h-11 cursor-pointer rounded-full border border-primary bg-white/80 px-3.5 text-[17px] font-normal text-primary sm:px-5">Sign in</button>
          <Button variant="dark" size="lg" className="px-4! text-[17px]! sm:px-[22px]!" onClick={() => setDialog('create')}>Create account</Button>
        </nav>
      </header>

      <section aria-label="How it works" className="relative mx-auto box-border max-w-[1200px] px-6 pt-3">
        <ol className="m-0 grid list-none grid-cols-1 gap-3.5 p-0 md:grid-cols-3">
          {STEPS.map(([n, title, sub, icon]) => (
            <li key={n} className="glass flex items-center gap-4 rounded-panel px-5 py-[18px] [--glass-alpha:.72]">
              <span aria-hidden="true" className="flex size-[54px] flex-none items-center justify-center rounded-full bg-primary">
                <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={icon} /></svg>
              </span>
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="text-xl tracking-[-0.3px]"><span className="text-primary tabular-nums">{n}</span> {title}</span>
                <span className="text-[15px] leading-[1.4] text-ink-secondary">{sub}</span>
              </span>
            </li>
          ))}
        </ol>
      </section>

      <main className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center gap-12 px-6 pt-12 pb-24">
        <section className="flex min-w-0 flex-[1_1_min(460px,100%)] flex-col items-start gap-[26px]">
          <span className="inline-flex items-center gap-2.5 rounded-full bg-white/85 px-[18px] py-2.5 text-lg font-normal text-primary-deep shadow-[0_6px_20px_rgba(28,30,84,.08)]">
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--color-primary)" strokeWidth="2" strokeLinecap="round" className="flex-none"><path d={MIC} /></svg>
            History-taking practice · Voice agent
          </span>
          <h1 className="m-0 text-[clamp(44px,5.6vw,72px)] leading-[1.02] font-light tracking-[-0.026em]">Practice the conversation before the real one.</h1>
          <p className="m-0 max-w-[540px] text-[21px] leading-normal text-ink-secondary">An AI tool that gets you ready for real patients.</p>
          <TactileButton className="min-h-[58px]! px-[30px]! text-[19px]!" onClick={start}>Start practicing <span aria-hidden="true">→</span></TactileButton>
        </section>

        <section aria-label="Product tour" className="min-w-0 flex-[1_1_min(520px,100%)]">
          <div className="mb-3.5 flex flex-wrap items-center gap-2">
            <div role="tablist" aria-label="Tour steps" className="inline-flex gap-1 rounded-full bg-white/80 p-[5px] shadow-[0_6px_20px_rgba(28,30,84,.08)]">
              {TABS.map(([id, label]) => (
                <button
                  key={id}
                  id={`tour-tab-${id}`}
                  type="button"
                  role="tab"
                  aria-selected={tab === id}
                  aria-controls={`tour-panel-${id}`}
                  onClick={() => setTab(id)}
                  className={`min-h-11 cursor-pointer rounded-full border-0 px-[22px] text-base font-normal transition-[color,background-color] duration-200 ${tab === id ? 'bg-primary text-white' : 'bg-transparent text-ink-secondary'}`}
                >
                  {label}
                </button>
              ))}
            </div>
            <button type="button" onClick={() => setPaused(!paused)}
              aria-label={paused ? 'Play tour' : 'Pause tour'} title={paused ? 'Play tour' : 'Pause tour'}
              className="inline-flex size-11 cursor-pointer items-center justify-center rounded-full border border-hairline bg-white/80 text-primary">
              <svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                {paused ? <path d="M4 2l9 6-9 6z" /> : <path d="M3 2h3v12H3zm7 0h3v12h-3z" />}
              </svg>
            </button>
          </div>
          <GlassPanel className="grid box-border min-h-[400px] p-5 [--glass-alpha:.82] sm:p-7">
            {TABS.map(([id]) => {
              const active = tab === id
              const Panel = TOUR_PANELS[id]
              return (
                <div key={id} id={`tour-panel-${id}`} role="tabpanel" aria-labelledby={`tour-tab-${id}`}
                  aria-hidden={!active} inert={!active}
                  className={`col-start-1 row-start-1 min-w-0 transition-opacity duration-300 ease-in-out motion-reduce:transition-none ${active ? 'opacity-100' : 'pointer-events-none opacity-0'}`}>
                  <Panel />
                </div>
              )
            })}
          </GlassPanel>
        </section>
      </main>
      <HomeDialogs dialog={dialog} go={setDialog} start={start} onClose={() => setDialog(null)} />
    </div>
  )
}
