import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { navigate } from '../../app/router'
import Button from '../ui/Button'
import Modal from '../ui/Modal'
import TactileButton from '../ui/TactileButton'

// Home pop-ups from D2-Home. All of it is mock: no field is read, stored or sent anywhere.
export type Dialog = 'road' | 'signin' | 'create' | 'quick'

// The only thing "signing in" does. Separate from localStudentId(), which progress is keyed on.
const SIGNED_IN = 'revelios-mock-signed-in'
export const isSignedIn = () => sessionStorage.getItem(SIGNED_IN) === '1'
function signInAsStudent() {
  sessionStorage.setItem(SIGNED_IN, '1')
  navigate('choose')
}

const TITLE_ID = 'home-dialog-title'
const FIELD = 'box-border min-h-11 w-full rounded-input border border-hairline-input bg-white px-3 text-[15px] text-ink'
const LABEL = 'flex min-w-0 flex-col gap-1.5 text-sm font-normal'
const LINK = 'inline-flex min-h-11 cursor-pointer items-center border-0 bg-transparent p-0 text-sm text-primary'
const DEMO_NOTE = "Demo version: sign-in isn't connected yet, so you can continue without an account."

function Title({ children }: { children: ReactNode }) {
  return <h2 id={TITLE_ID} tabIndex={-1} className="m-0 pr-10 text-[30px] leading-tight font-light tracking-[-0.6px] outline-none">{children}</h2>
}

function Form({ onSubmit, children }: { onSubmit: () => void; children: ReactNode }) {
  return (
    <form noValidate className="flex flex-col gap-4 p-6 sm:p-8" onSubmit={(e: FormEvent) => { e.preventDefault(); onSubmit() }}>
      {children}
    </form>
  )
}

function Email({ label }: { label: string }) {
  return <label className={LABEL}>{label}<input type="email" autoComplete="off" placeholder="name@university.edu" className={FIELD} /></label>
}

function Password({ label = 'Password' }: { label?: string }) {
  return <label className={LABEL}>{label}<input type="password" autoComplete="new-password" className={FIELD} /></label>
}

function Choice({ on, onClick, className = '', children }: { on: boolean; onClick: () => void; className?: string; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={`min-h-11 cursor-pointer rounded-full border px-[18px] text-[15px] font-normal ${on ? 'border-primary bg-primary text-white' : 'border-hairline bg-white text-ink-secondary'} ${className}`}
    >
      {children}
    </button>
  )
}

function Quick({ go }: { go: (d: Dialog) => void }) {
  return (
    <Form onSubmit={signInAsStudent}>
      <div className="flex flex-col gap-1.5">
        <Title>Sign in to start practicing</Title>
        <p className="m-0 text-[15px] text-ink-secondary">One step, then you pick your patient.</p>
      </div>
      <Email label="Email" />
      <Password />
      <TactileButton type="submit" className="min-h-[52px]! text-[17px]!">Sign in and start <span aria-hidden="true">→</span></TactileButton>
      <p className="m-0 flex flex-wrap items-center justify-center gap-x-1.5 text-sm text-ink-secondary">
        No account yet? <button type="button" className={LINK} onClick={() => go('create')}>Create one</button>
      </p>
      <p className="m-0 text-[13px] text-ink-secondary">{DEMO_NOTE}</p>
    </Form>
  )
}

function SignIn({ go }: { go: (d: Dialog) => void }) {
  const [role, setRole] = useState<'student' | 'supervisor'>('student')
  const student = role === 'student'
  return (
    <Form onSubmit={() => (student ? signInAsStudent() : navigate('supervisor'))}>
      <Title>{student ? 'Welcome, future Doctor' : 'Welcome, Doctor'}</Title>
      <fieldset className="m-0 grid grid-cols-2 gap-2 border-0 p-0">
        <legend className="mb-2 p-0 text-sm">You're signing in as:</legend>
        {([['student', 'Medical student'], ['supervisor', 'Supervising doctor']] as const).map(([id, label]) => (
          <button
            key={id}
            type="button"
            aria-pressed={role === id}
            onClick={() => setRole(id)}
            className={`min-h-12 cursor-pointer rounded-card px-2 text-[15px] font-normal ${role === id ? 'border-[1.5px] border-primary bg-white text-ink shadow-[0_0_0_4px_rgba(83,58,253,.12)]' : 'border border-hairline bg-white/55 text-ink-secondary'}`}
          >
            {label}
          </button>
        ))}
      </fieldset>
      <Email label="University or personal email" />
      <Password />
      <button type="button" className={`${LINK} self-end`} onClick={() => go('create')}>Create account</button>
      <TactileButton type="submit" className="min-h-[52px]! text-[17px]!">{student ? 'Sign in as student' : 'Sign in as supervisor'} <span aria-hidden="true">→</span></TactileButton>
      <p className="m-0 text-[13px] text-ink-secondary">{DEMO_NOTE}</p>
    </Form>
  )
}

function CreateAccount() {
  const [year, setYear] = useState(3)
  return (
    <Form onSubmit={signInAsStudent}>
      <Title>Help us build your profile</Title>
      <div className="grid gap-3.5 sm:grid-cols-2">
        <label className={LABEL}>First name<input autoComplete="off" className={FIELD} /></label>
        <label className={LABEL}>Last name<input autoComplete="off" className={FIELD} /></label>
        <label className={LABEL}>University<select className={FIELD}><option>TUM</option><option>LMU Munich</option><option>Other</option></select></label>
        <Email label="University or personal email" />
        <Password />
        <Password label="Confirm password" />
        <label className={`${LABEL} sm:col-span-2`}>
          Supervising doctor
          <select className={FIELD}><option>Dr. Anna Weber · Internal medicine</option><option>No supervisor yet</option></select>
        </label>
      </div>
      <fieldset className="m-0 border-0 p-0">
        <legend className="mb-2 p-0 text-sm">Year of study</legend>
        <div className="flex flex-wrap gap-2">
          {[1, 2, 3, 4, 5, 6].map((n) => <Choice key={n} on={n === year} onClick={() => setYear(n)} className="min-w-12">{n}</Choice>)}
        </div>
      </fieldset>
      <label className="flex min-h-11 items-center gap-2.5 text-[15px]">
        <input type="checkbox" defaultChecked className="size-5 flex-none accent-primary" />
        <span className="flex flex-col">
          Share my sessions with my supervisor
          <span className="text-[13px] text-ink-secondary">Transcript, audio and feedback · change any time</span>
        </span>
      </label>
      <TactileButton type="submit" className="min-h-[52px]! text-[17px]!">Create account and pick a patient <span aria-hidden="true">→</span></TactileButton>
      <p className="m-0 text-[13px] text-ink-secondary">{DEMO_NOTE}</p>
    </Form>
  )
}

const MOCK = 'Mock in demo'
const ROADS = {
  student: [
    ['Create your account', 'Name, university, email. Thirty seconds.', 'Once'],
    ['Pick a patient', 'Open a folder. The reception note says why they came.', '4 patients'],
    ['Interview by voice', 'Talk naturally, or type a question.', 'Voice or text'],
    ['Score and reflect', 'See what you covered and missed, then ask your supervisor.', 'After each session'],
  ],
  supervisor: [
    ['Create your account', 'Sign up as a supervising doctor.', MOCK],
    ['Follow your students', 'See each session’s score and the exact quotes.', MOCK],
    ['Answer questions', 'Students ask after a session; you reply.', MOCK],
    ['Create patients', 'Build new cases with a personality and hidden facts.', MOCK],
  ],
}

function Roadmap({ go, start }: { go: (d: Dialog) => void; start: () => void }) {
  const [track, setTrack] = useState<keyof typeof ROADS>('student')
  return (
    <div className="flex flex-col gap-[22px] p-6 sm:p-[34px]">
      <div className="flex flex-wrap items-end justify-between gap-5 sm:pr-10">
        <div className="flex flex-col gap-1.5">
          <Title>How Revelios works</Title>
          <p className="m-0 text-base text-ink-secondary">A short roadmap, so you know what happens at each step.</p>
        </div>
        <div role="group" aria-label="Who are you" className="inline-flex flex-wrap gap-1 rounded-full bg-pale-soft p-1">
          {([['student', 'Medical student'], ['supervisor', 'Senior doctor']] as const).map(([id, label]) => (
            <Choice key={id} on={track === id} onClick={() => setTrack(id)} className={track === id ? '' : 'border-transparent! bg-transparent!'}>{label}</Choice>
          ))}
        </div>
      </div>
      <ol className="m-0 grid list-none grid-cols-[repeat(auto-fit,minmax(min(200px,100%),1fr))] gap-3.5 p-0">
        {ROADS[track].map(([title, sub, tag], i) => (
          <li key={title} className="flex flex-col gap-2.5 rounded-[14px] border border-hairline bg-canvas-soft p-5">
            <span aria-hidden="true" className="flex size-9 items-center justify-center rounded-full bg-primary text-[15px] text-white">{i + 1}</span>
            <span className="text-lg tracking-[-0.2px]">{title}</span>
            <span className="text-sm leading-[1.45] text-ink-secondary">{sub}</span>
            <span className="mt-auto self-start rounded-full border border-hairline bg-white px-[9px] py-[3px] text-xs text-ink-secondary">{tag}</span>
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap justify-end gap-2.5 pb-1">
        <Button variant="secondary" size="lg" onClick={() => go('create')}>Create account</Button>
        <TactileButton onClick={start}>Start practicing <span aria-hidden="true">→</span></TactileButton>
      </div>
    </div>
  )
}

const WIDTH: Record<Dialog, string> = { quick: 'max-w-[420px]', signin: 'max-w-[480px]', create: 'max-w-[640px]', road: 'max-w-[980px]' }

// One Modal for all four, so moving between them keeps the focus trap and the button to return to.
export default function HomeDialogs({ dialog, go, start, onClose }: { dialog: Dialog | null; go: (d: Dialog) => void; start: () => void; onClose: () => void }) {
  const shown = useRef<Dialog | null>(null)
  useEffect(() => {
    if (shown.current && dialog && shown.current !== dialog) document.getElementById(TITLE_ID)?.focus()
    shown.current = dialog
  }, [dialog])
  return (
    <Modal open={!!dialog} onClose={onClose} labelledBy={TITLE_ID} className={dialog ? WIDTH[dialog] : ''}>
      {dialog === 'quick' && <Quick go={go} />}
      {dialog === 'signin' && <SignIn go={go} />}
      {dialog === 'create' && <CreateAccount />}
      {dialog === 'road' && <Roadmap go={go} start={start} />}
    </Modal>
  )
}
