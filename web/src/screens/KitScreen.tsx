import { useState, type ReactNode } from 'react'
import Accordion, { Chevron, Collapse } from '../components/ui/Accordion'
import Button from '../components/ui/Button'
import GlassPanel from '../components/ui/GlassPanel'
import HoldToConfirm from '../components/ui/HoldToConfirm'
import Logo from '../components/ui/Logo'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import Modal from '../components/ui/Modal'
import PatientFolder from '../components/ui/PatientFolder'
import PatientSheet from '../components/ui/PatientSheet'
import Stepper from '../components/ui/Stepper'
import TactileButton from '../components/ui/TactileButton'
import Toast, { useToast } from '../components/ui/Toast'
import Waveform from '../components/ui/Waveform'
import { KLAUS, klausFields, PILE } from '../mock/patient'
import { REPORT } from '../mock/report'
import { REVIEW_WAVE } from '../mock/supervisor'

// Component gallery (#kit): every ui component in its states, for checking against design-ref.

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 border-t border-hairline pt-6">
      <h2 className="m-0 text-xl font-light tracking-[-0.2px]">{title}</h2>
      {children}
    </section>
  )
}

function Label({ children }: { children: ReactNode }) {
  return <span className="text-[13px] text-ink-mute">{children}</span>
}

const SWATCHES = [
  ['primary', 'bg-primary'], ['primary-deep', 'bg-primary-deep'], ['primary-press', 'bg-primary-press'], ['primary-soft', 'bg-primary-soft'],
  ['pale', 'bg-pale'], ['pale-soft', 'bg-pale-soft'], ['brand-dark', 'bg-brand-dark'], ['ink', 'bg-ink'], ['ink-secondary', 'bg-ink-secondary'],
  ['ink-mute', 'bg-ink-mute'], ['ink-faint', 'bg-ink-faint'], ['canvas', 'bg-canvas'], ['canvas-soft', 'bg-canvas-soft'], ['canvas-cream', 'bg-canvas-cream'],
  ['hairline', 'bg-hairline'], ['hairline-input', 'bg-hairline-input'], ['ruby', 'bg-ruby'], ['magenta', 'bg-magenta'], ['folder-tab', 'bg-folder-tab'],
  ['paper', 'bg-paper'], ['paper-line', 'bg-paper-line'],
]

// Full class names so Tailwind generates them; each box replays on "Replay".
const ANIMS = [
  'animate-rise', 'animate-word', 'animate-deal', 'animate-in-right', 'animate-sheet', 'animate-pop', 'animate-highlight', 'animate-toast',
  'animate-halo', 'animate-talk-ring', 'animate-dot', 'animate-bar', 'animate-bar-fill', 'animate-play', 'sweep', 'animate-drift1',
]

export default function KitScreen() {
  const [openFolder, setOpenFolder] = useState(false)
  const [hover, setHover] = useState(false)
  const [openC, setOpenC] = useState(0)
  const [openM, setOpenM] = useState(-1)
  const [example, setExample] = useState(false)
  const [level, setLevel] = useState(0.6)
  const [shown, flash] = useToast()
  const [replay, setReplay] = useState(0)
  const [held, setHeld] = useState(false)
  const [modal, setModal] = useState(false)

  return (
    <main className="relative min-h-screen overflow-hidden pb-24">
      <MeshBackground {...MESH.profile} />
      <div className="relative mx-auto box-border flex max-w-[1200px] flex-col gap-10 px-6 py-12">
        <header className="flex flex-col gap-2">
          <span className="text-[13px] font-normal text-primary-deep">Revelios · ui kit</span>
          <h1 className="m-0 text-[48px] leading-[1.1] font-light tracking-[-0.96px]">Component gallery</h1>
          <p className="m-0 text-[17px] text-ink-secondary">Every shared component in its states. Source of truth: web/design-ref/.</p>
        </header>

        <Section title="Tokens">
          <div className="grid grid-cols-[repeat(auto-fill,minmax(130px,1fr))] gap-3">
            {SWATCHES.map(([name, cls]) => (
              <div key={name} className="flex flex-col gap-1.5">
                <span className={`h-12 rounded-card border border-hairline ${cls}`} />
                <Label>{name}</Label>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap items-baseline gap-8">
            <span className="text-[56px] leading-none font-light tracking-[-1.4px]">Inter 300</span>
            <span className="text-[20px] font-normal">Inter 400</span>
            <span className="text-[20px] font-medium tracking-[-0.4px]">Revelios 500</span>
            <span className="font-hand text-[30px] text-brand-dark">Caveat handwriting</span>
          </div>
        </Section>

        <Section title="MeshBackground">
          <div className="grid gap-4 md:grid-cols-3">
            {(['home', 'choose', 'practise', 'feedback', 'supervisor', 'login'] as const).map((k) => (
              <div key={k} className="relative h-48 overflow-hidden rounded-panel border border-hairline bg-canvas-soft">
                <MeshBackground {...MESH[k]} />
                <span className="relative m-3 inline-block rounded-full bg-white/70 px-2.5 py-1 text-[13px] font-normal text-primary-deep">MESH.{k}</span>
              </div>
            ))}
          </div>
        </Section>

        <Section title="GlassPanel">
          <div className="relative overflow-hidden rounded-panel p-6">
            <MeshBackground {...MESH.practise} />
            <div className="relative flex flex-wrap gap-4">
              <GlassPanel className="flex-1 p-6">Default glass (alpha .8)</GlassPanel>
              <GlassPanel className="flex-1 p-6 [--glass-alpha:.74]">Practise glass (alpha .74)</GlassPanel>
              <GlassPanel as="section" className="flex-1 rounded-sheet p-6 [--glass-alpha:.86]">Help sheet (alpha .86, radius 20)</GlassPanel>
            </div>
          </div>
        </Section>

        <Section title="Button">
          {(['md', 'lg', 'talk'] as const).map((size) => (
            <div key={size} className="flex flex-wrap items-center gap-3">
              <span className="w-16"><Label>{size}</Label></span>
              <Button size={size}>Primary</Button>
              <Button size={size} variant="secondary">Secondary</Button>
              <Button size={size} variant="dark">Dark</Button>
              <Button size={size} disabled>Disabled</Button>
            </div>
          ))}
          <div className="flex flex-wrap items-center gap-3">
            <span className="w-16"><Label>to</Label></span>
            <Button size="lg" to="choose">Start practising <span aria-hidden="true">→</span></Button>
            <Button size="talk" className="bg-primary-press">
              <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
              Listening — release to send
            </Button>
          </div>
        </Section>

        <Section title="Logo">
          <div className="flex flex-wrap items-center gap-8"><Logo /><Logo inactive /><Label>link to Home · inactive during an interview</Label></div>
        </Section>

        <Section title="TactileButton">
          <div className="flex flex-wrap items-center gap-4 pb-2">
            <TactileButton>Start practising <span aria-hidden="true">→</span></TactileButton>
            <TactileButton disabled>Disabled</TactileButton>
          </div>
        </Section>

        <Section title="HoldToConfirm">
          <div className="flex flex-wrap items-start gap-6">
            <HoldToConfirm filled={held} onConfirm={() => setHeld(true)}>{held ? 'Conversation running' : 'Hold to start the conversation'}</HoldToConfirm>
            <HoldToConfirm disabled onConfirm={() => undefined}>Disabled</HoldToConfirm>
            <Button variant="secondary" onClick={() => setHeld(false)}>Reset</Button>
          </div>
        </Section>

        <Section title="Modal">
          <div><Button onClick={() => setModal(true)}>Open modal</Button></div>
          <Modal open={modal} onClose={() => setModal(false)} labelledBy="kit-modal" className="max-w-[480px]">
            <div className="flex flex-col gap-4 p-8">
              <h3 id="kit-modal" className="m-0 text-[28px] font-light tracking-[-0.5px]">Modal title</h3>
              <label className="flex flex-col gap-1.5 text-sm font-normal">
                First field
                <input className="min-h-11 rounded-input border border-hairline-input bg-white px-3 text-[15px]" />
              </label>
              <TactileButton onClick={() => setModal(false)}>Done</TactileButton>
            </div>
          </Modal>
        </Section>

        <Section title="Stepper">
          {[0, 1, 2].map((a) => (
            <Stepper key={a} active={a} className="max-w-[560px]" />
          ))}
        </Section>

        <Section title="PatientFolder">
          <div className="flex flex-wrap items-end gap-8 pt-12">
            <div className="flex flex-col items-center gap-3">
              <PatientFolder patient={KLAUS} lifted={hover} onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)} onClick={() => setOpenFolder((o) => !o)} open={openFolder} />
              <Label>interactive: hover lifts, click flips</Label>
            </div>
            <div className="flex flex-col items-center gap-3">
              <PatientFolder patient={KLAUS} lifted />
              <Label>lifted</Label>
            </div>
            <div className="flex flex-col items-center gap-3">
              <PatientFolder patient={KLAUS} open />
              <Label>open</Label>
            </div>
            <div className="flex flex-col items-center gap-3">
              <PatientFolder patient={PILE[1]} />
              <Label>placeholder patient</Label>
            </div>
            <div className="flex flex-col items-center gap-3">
              <PatientFolder patient={PILE[2]} />
              <Label>locked</Label>
            </div>
          </div>
        </Section>

        <Section title="PatientSheet">
          <div className="flex flex-wrap items-start gap-8 pt-4">
            <div className="flex w-[296px] flex-col gap-3">
              <PatientSheet fields={klausFields()} />
              <Label>md · before unlock</Label>
            </div>
            <div className="flex w-[296px] flex-col gap-3">
              <PatientSheet key={replay} fields={klausFields(true)} fresh="Symptoms" />
              <Label>md · Symptoms just unlocked (highlight)</Label>
            </div>
            <div className="flex w-[280px] flex-col gap-3">
              <PatientSheet fields={KLAUS.fields} size="sm" />
              <Label>sm · back of folder</Label>
            </div>
          </div>
        </Section>

        <Section title="Accordion">
          <div className="grid gap-5 md:grid-cols-2">
            <GlassPanel className="flex flex-col gap-1.5 p-6">
              <h3 className="m-0 mb-2 text-xl font-light">Covered · with evidence</h3>
              {REPORT.covered.map((c, i) => (
                <Accordion
                  key={c.k}
                  open={openC === i}
                  onToggle={() => setOpenC(openC === i ? -1 : i)}
                  chevron="none"
                  summary={
                    <span className="flex flex-col gap-1">
                      <span className="flex items-center justify-between gap-2">
                        <span>{c.k}</span>
                        <span className="flex items-center gap-2.5">
                          <span className={`rounded-full px-[9px] py-[3px] text-xs ${c.tone === 'pale' ? 'bg-pale-soft text-primary-press' : 'bg-canvas-cream text-ink-secondary'}`}>{c.tag}</span>
                          <Chevron open={openC === i} />
                        </span>
                      </span>
                      <span className="text-[15px] font-light text-ink-secondary">“{c.quote}”</span>
                    </span>
                  }
                >
                  {c.ctx.map((x) => (
                    <div key={x.n} className="flex gap-2.5 text-sm leading-[1.45]">
                      <span className="w-[54px] flex-none text-ink-mute tabular-nums">turn {x.n}</span>
                      <span className={x.role === 'student' ? 'text-primary' : 'text-ink'}>
                        <strong className="font-normal">{x.role === 'student' ? 'You' : 'Klaus'}:</strong> {x.text}
                      </span>
                    </div>
                  ))}
                  <span className="text-sm text-ink-secondary">{c.note}</span>
                </Accordion>
              ))}
            </GlassPanel>
            <GlassPanel className="flex flex-col gap-1.5 p-6">
              <h3 className="m-0 mb-2 text-xl font-light">Missed · worth asking next time</h3>
              {REPORT.missed.map((m, i) => (
                <Accordion key={i} tone="warm" open={openM === i} onToggle={() => setOpenM(openM === i ? -1 : i)} summary={m}>
                  <span className="text-sm text-ink-secondary">
                    A question that would have opened it: <em>{REPORT.missedHint}</em>
                  </span>
                </Accordion>
              ))}
              <div className="mt-4 flex flex-col gap-3">
                <Button variant="secondary" className="min-h-10 self-start px-3.5 text-sm" onClick={() => setExample(!example)}>
                  {example ? 'Hide example' : 'Show an example'}
                </Button>
                <Collapse open={example}>
                  <div className="grid grid-cols-2 gap-2.5">
                    <div className="rounded-card bg-canvas-cream p-3.5"><span className="mb-1 block text-xs text-ink-secondary">Weaker</span>{REPORT.wentWell.weak}</div>
                    <div className="rounded-card bg-pale-soft p-3.5"><span className="mb-1 block text-xs text-primary-press">Stronger</span>{REPORT.wentWell.strong}</div>
                  </div>
                </Collapse>
              </div>
            </GlassPanel>
          </div>
        </Section>

        <Section title="Toast">
          <div className="flex items-center gap-3.5">
            <Button onClick={flash}>Send comment</Button>
            <Toast show={shown}>Sent to Lena ✓</Toast>
          </div>
        </Section>

        <Section title="Waveform">
          <div className="flex flex-wrap items-end gap-10">
            <div className="flex flex-col gap-3"><Waveform /><Label>animated (default)</Label></div>
            <div className="flex flex-col gap-3"><Waveform bars={[26, 16, 28, 12, 22, 18, 26, 10]} gap={3} /><Label>Home, 8 bars</Label></div>
            <div className="flex flex-col gap-3">
              <Waveform level={level} />
              <label className="flex items-center gap-2 text-[13px] text-ink-mute">
                level {level.toFixed(2)}
                <input type="range" min={0} max={1} step={0.01} value={level} onChange={(e) => setLevel(Number(e.target.value))} />
              </label>
            </div>
            <div className="flex min-w-[320px] flex-1 flex-col gap-3"><Waveform bars={REVIEW_WAVE} level={1} color="#b9b9f9" gap={3} height={32} /><Label>static (level 1), Supervisor recording</Label></div>
          </div>
        </Section>

        <Section title="Animations">
          <div><Button variant="secondary" onClick={() => setReplay((r) => r + 1)}>Replay</Button></div>
          <div key={replay} className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3">
            {ANIMS.map((a) => (
              <div key={a} className="flex flex-col gap-2">
                <div className="relative flex h-16 items-center justify-center overflow-hidden rounded-card border border-hairline bg-white">
                  {a === 'animate-bar-fill' || a === 'animate-play' ? (
                    <span className={`absolute top-0 bottom-0 left-0 w-full bg-pale ${a}`} />
                  ) : a === 'animate-dot' ? (
                    <span className="flex gap-1">{[0, 0.2, 0.4].map((d) => <span key={d} className="size-1.5 animate-dot rounded-full bg-ink" style={{ animationDelay: `${d}s` }} />)}</span>
                  ) : (
                    <span className={`inline-block rounded-full bg-primary px-3 py-1 text-xs text-white ${a} ${a === 'sweep' ? 'bg-transparent text-ink [animation-delay:0s]' : ''}`}>{a.replace('animate-', '')}</span>
                  )}
                </div>
                <Label>{a}</Label>
              </div>
            ))}
            <div className="flex flex-col gap-2">
              <div className="flex h-16 items-center justify-center rounded-card border border-hairline bg-white">
                <svg viewBox="0 0 480 60" className="h-10 w-full" aria-hidden="true"><path className="draw" d="M0 52 C 80 50, 120 44, 160 40 S 260 30, 320 22 S 420 10, 480 6" fill="none" stroke="#533afd" strokeWidth="2.5" strokeLinecap="round" /></svg>
              </div>
              <Label>draw</Label>
            </div>
          </div>
        </Section>
      </div>
    </main>
  )
}
