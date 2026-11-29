import { useEffect, useState, type ReactNode } from 'react'
import { preloadAvatar } from '../avatar'
import Button from '../components/ui/Button'
import Logo from '../components/ui/Logo'
import Modal from '../components/ui/Modal'
import StaticBackground from '../components/ui/StaticBackground'
import Stepper from '../components/ui/Stepper'
import TactileButton from '../components/ui/TactileButton'
import ClassAccess from '../components/practise/ClassAccess'
import type { Classroom } from '../api/classroom'
import { PATIENTS, classFile, localStudentId, saveSelection } from '../api/patients'

// Built from web/design-ref/D2-Choose.dc.html. The pile needs 1200px; below that the folders sit in a grid.
const POSE = ['xl:mt-11 xl:-rotate-8', 'xl:mt-4 xl:-ml-[50px] xl:-rotate-3', 'xl:mt-2 xl:-ml-[50px] xl:rotate-2', 'xl:mt-[30px] xl:-ml-[50px] xl:rotate-7']

const Clip = ({ className }: { className: string }) => (
  <svg aria-hidden="true" width="22" height="70" viewBox="0 0 22 70" className={`absolute ${className}`} fill="none" stroke="#8fa9c4" strokeWidth="2.5" strokeLinecap="round">
    <path d="M6 20V8a5 5 0 0 1 10 0v48a8 8 0 0 1-16 0V18" />
  </svg>
)

function Row({ label, children, note }: { label: string; children: ReactNode; note?: string }) {
  return (
    <div className="border-b border-dotted border-hairline-input pb-1.5">
      <span className="block text-xs tracking-[1.5px] text-ink-secondary uppercase">{label}</span>
      <span className="font-hand text-[30px] leading-tight text-brand-dark">{children}</span>
      {note && <span className="block text-[13px] text-ink-secondary">{note}</span>}
    </div>
  )
}

export default function ChooseScreen() {
  const [selected, setSelected] = useState<string | null>(null)
  // Download the 3D patients while the student picks one, so Practise opens with the face ready.
  useEffect(() => PATIENTS.forEach((p) => preloadAvatar({ age: p.age ?? null }, p.id)), [])
  const [classOpen, setClassOpen] = useState(false)
  const [classroom, setClassroom] = useState<Classroom | null>(null)
  const assigned = classroom?.patients.find((p) => p.id === selected)
  const chosen = assigned ? classFile(assigned) : PATIENTS.find((p) => p.id === selected)
  const field = (k: string) => chosen?.fields.find((f) => f.k === k)?.v

  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-white">
      <StaticBackground />
      <WaitingRoom />
      <header className="relative mx-auto box-border flex w-full max-w-[1200px] flex-wrap items-center justify-between gap-6 px-6 py-[18px]">
        <Logo />
        <Stepper active={0} className="order-last min-w-0 flex-[1_0_100%] md:order-none md:flex-[0_1_520px]" />
        <div className="flex flex-wrap gap-2"><Button variant="secondary" onClick={() => setClassOpen(true)}>My class</Button>
          <Button variant="secondary" to="progress">My progress</Button></div>
      </header>

      <main className="relative mx-auto box-border flex w-full max-w-[1200px] flex-1 flex-col items-center gap-2.5 px-6 pt-8 pb-16 text-center">
        <h1 className="m-0 text-[clamp(36px,5vw,56px)] leading-tight font-light tracking-[-0.025em]">Pick one patient to practice on</h1>
        <p className="m-0 text-[19px] text-ink-secondary">
          Hover the pile, then click a folder to open it.
          <br />
          The reception note says why they came. Everything else you find out by talking to them.
        </p>
        <ul className="m-0 mt-14 grid list-none grid-cols-1 gap-x-8 gap-y-14 p-0 sm:grid-cols-2 xl:flex xl:items-start xl:justify-center xl:gap-0">
          {PATIENTS.map((p, i) => (
            <li key={p.id} className={`relative ${POSE[i]}`} style={{ zIndex: i + 1 }}>
              <button
                type="button"
                aria-label={`Open folder: ${p.name}, ${p.age}`}
                aria-haspopup="dialog"
                onClick={() => setSelected(p.id)}
                className="folder relative h-[430px] w-[min(330px,calc(100vw-48px))] cursor-pointer rounded-2xl border-0 bg-folder p-0 text-inherit"
              >
                <span className="absolute -top-[30px] left-7 rounded-t-[10px] bg-folder-tab px-[18px] py-2 text-sm tracking-[2px] text-brand-dark uppercase">{p.no}</span>
                <span className="box-border flex h-full flex-col items-start gap-[18px] px-[26px] pt-[26px] pb-[22px] text-left">
                  <span className="self-stretch rounded bg-paper px-4 py-2.5 shadow-paper">
                    <span className="block text-[11px] tracking-[2px] text-ink-secondary">PATIENT</span>
                    <span className="font-hand text-[38px] leading-none text-brand-dark">{p.name}</span>
                  </span>
                  <img src={p.photo} alt="" className="h-[170px] w-[150px] -rotate-2 border-[6px] border-white bg-[#efe3cc] object-cover object-[center_30%] shadow-[0_4px_12px_rgba(28,30,84,.12)]" />
                  <span className="text-[22px] text-ink-secondary">{p.sub}</span>
                  <span className="mt-auto text-[17px] text-primary">Open folder</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        {!!classroom?.patients.length && <section className="mt-8 w-full max-w-[900px] text-left">
          <h2 className="text-2xl font-light">Class patients</h2>
          <div className="grid gap-4 sm:grid-cols-2">{classroom.patients.map((p) =>
            <button key={p.id} type="button" aria-haspopup="dialog" onClick={() => setSelected(p.id)}
              className="flex min-w-0 cursor-pointer flex-wrap items-center justify-between gap-2 rounded-folder border border-paper-line bg-folder px-5 py-4 text-left shadow-paper">
              <span className="break-words font-hand text-3xl">{p.name}</span><span>{p.age} years</span>
            </button>)}</div>
        </section>}
      </main>
      <ClassAccess open={classOpen} onClose={() => setClassOpen(false)} onLoad={setClassroom} />

      <Modal open={!!chosen} onClose={() => setSelected(null)} labelledBy="fiche-title" className="max-w-[980px] bg-folder!">
        {chosen && (
          <div className="p-3 sm:p-[26px]">
            <div className="relative flex flex-wrap gap-x-9 gap-y-6 rounded-lg bg-paper px-5 pt-12 pb-6 shadow-paper sm:px-11 sm:pt-10 sm:pb-[34px]">
              <Clip className="-top-4 right-[90px]" />
              <div className="flex flex-[1_0_220px] flex-col items-center gap-3.5 md:flex-[0_0_220px]">
                {chosen.photo && <img src={chosen.photo} alt={`${chosen.name}, patient avatar`} className="box-border h-[250px] w-[220px] border-8 border-white bg-[#efe3cc] object-cover object-[center_30%] shadow-[0_6px_16px_rgba(28,30,84,.14)]" />}
                <span className="text-[13px] tracking-[2px] text-ink-secondary uppercase">{chosen.no}</span>
              </div>
              <div className="flex min-w-0 flex-[1_1_min(420px,100%)] flex-col gap-3.5">
                <h2 id="fiche-title" className="m-0 border-b-2 border-ink pb-3 text-base font-normal tracking-[4px] uppercase">Patient information · reception</h2>
                <div className="grid grid-cols-2 gap-x-6">
                  <Row label="Name">{chosen.name}</Row>
                  <Row label="Age">{chosen.age}</Row>
                </div>
                {!assigned && <>
                <Row label="Reason for visit · in the patient’s words">{field('Reason for visit')}</Row>
                {/* Same opening fact as the reason for visit: every other symptom stays gated behind a question. */}
                <Row label="Symptoms noted at the desk" note="Everything else: find out in the conversation.">Chest tightness</Row>
                <Row label="Past appointments">{field('Past appointments')}</Row></>}
                <div className="flex justify-end pt-2.5 pb-1">
                  <TactileButton to="practise" className="min-h-14! px-7! text-lg!" onClick={() => saveSelection({ persona: chosen.id, studentId: localStudentId(), accessToken: '', mode: 'voice', patient: assigned })}>
                    Start practice session <span aria-hidden="true">→</span>
                  </TactileButton>
                </div>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}

// Waiting-room line art, from D2-Choose.
function WaitingRoom() {
  return (
    <svg aria-hidden="true" viewBox="0 0 1440 300" preserveAspectRatio="xMidYMax meet" className="absolute inset-x-0 bottom-0 h-[300px] w-full opacity-80" fill="none" stroke="#8fa9c4" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="120" cy="70" r="36" /><path d="M120 70V48M120 70l14 9" />
      <rect x="1200" y="40" width="150" height="54" rx="8" /><path d="M1220 60h100M1220 74h60" stroke="#b9b9f9" strokeWidth="5" />
      <path d="M40 220h300M60 220v-46a10 10 0 0 1 10-10h50a10 10 0 0 1 10 10v46M60 192h70M70 220v40M120 220v40M160 220v-46a10 10 0 0 1 10-10h50a10 10 0 0 1 10 10v46M160 192h70M170 220v40M220 220v40M260 220v-46a10 10 0 0 1 10-10h50a10 10 0 0 1 10 10v46M260 192h70M270 220v40M320 220v40" />
      <path d="M1100 220h300M1120 220v-46a10 10 0 0 1 10-10h50a10 10 0 0 1 10 10v46M1120 192h70M1130 220v40M1180 220v40M1220 220v-46a10 10 0 0 1 10-10h50a10 10 0 0 1 10 10v46M1220 192h70M1230 220v40M1280 220v40" />
      <path d="M1360 262h40l-6-46h-28zM1380 216c-18-28-22-54-8-72M1380 216c12-28 26-44 36-50" stroke="#9cc5a8" />
      <path d="M0 290h1440" strokeWidth="1" />
    </svg>
  )
}
