import { useEffect, useState } from 'react'
import { workspace, type Workspace } from '../api/classroom'
import { useRoute } from '../app/router'
import StudentProgress from '../components/supervisor/StudentProgress'
import { DEMO_STUDENTS } from '../mock/classroom'
import TeacherHeader from '../components/supervisor/TeacherHeader'
import { PATIENTS } from '../api/patients'
import TactileButton from '../components/ui/TactileButton'
import GlassPanel from '../components/ui/GlassPanel'
import StaticBackground from '../components/ui/StaticBackground'

const BUILT_IN_TRAITS: Record<string, string> = {
  patient_01: 'Reserved and understated', patient_02: 'Anxious and talkative',
  patient_03: 'Friendly and sociable', patient_04: 'Skeptical and questioning',
}

export default function SupervisorScreen() {
  const patientsTab = useRoute() === 'teacher-patients'
  const [selected, setSelected] = useState<Workspace['students'][number] | null>(null)
  const [data, setData] = useState<Workspace | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setError('')
    workspace().then((result) => { if (active) setData(result) })
      .catch((e: Error) => { if (active) setError(e.message) })
    return () => { active = false }
  }, [patientsTab])
  return <div className="relative min-h-screen overflow-hidden bg-white">
    <StaticBackground />
    <TeacherHeader onStudents={() => setSelected(null)} />
    <main className="relative mx-auto flex w-full max-w-[1200px] flex-col gap-6 px-5 pt-8 pb-16 sm:px-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0"><p className="m-0 mb-2 text-sm text-ink-secondary">Teacher workspace</p>
          <h1 className="m-0 break-words text-[clamp(36px,5vw,56px)] leading-tight font-light tracking-[-0.025em]">{patientsTab ? 'Patients' : selected?.display_name || 'Students'}</h1></div>
        {patientsTab && <TactileButton to="create">Create a patient</TactileButton>}
      </header>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!data && !error && <p role="status">Loading your workspace…</p>}
      {data && !patientsTab && !selected && <>
        <GlassPanel className="flex flex-wrap items-center justify-between gap-4 p-6">
          <div><h2 className="m-0 text-xl font-medium">Invite students</h2>
            <p className="mb-0 text-sm text-ink-secondary">Students can enter this code under My class when choosing a patient.</p></div>
          <code className="select-all rounded-input bg-pale-soft px-4 py-3 text-xl tracking-widest text-primary-press">{data.class_code}</code>
        </GlassPanel>
        <GlassPanel className="overflow-x-auto p-2 sm:p-5">
          <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">Practice activity since joining your class</caption>
              <thead className="text-ink-secondary"><tr>{['Student', 'Sessions started', 'Completed', 'Last practice'].map((title) => <th key={title} className="p-3 font-medium">{title}</th>)}</tr></thead>
              <tbody>{[...data.students, ...DEMO_STUDENTS].map((s) => <tr key={s.id} className="border-t border-hairline">
                <td className="p-3 font-medium"><button type="button" className="cursor-pointer border-0 bg-transparent py-2 text-left text-primary underline-offset-4 hover:underline" onClick={() => setSelected(s)}>{s.display_name} →</button>{s.demo && <span className="ml-2 text-xs text-ink-mute">Demo</span>}</td><td className="p-3">{s.sessions}</td>
                <td className="p-3">{s.completed}</td><td className="p-3">{s.last_practice ? new Date(s.last_practice).toLocaleString() : 'No sessions yet'}</td>
              </tr>)}</tbody>
            </table>
        </GlassPanel>

      </>}
      {data && !patientsTab && selected && <StudentProgress key={selected.id} student={selected} />}
      {data && patientsTab && <section aria-label="Patient files" className="pt-4 pb-10">
        <div className="grid gap-x-8 gap-y-12 md:grid-cols-2">
          {[
            ...data.patients,
            ...PATIENTS.map((p) => ({
              ...p, personality: BUILT_IN_TRAITS[p.id], symptoms: p.fields.find((f) => f.k === 'Reason for visit')?.v,
            })),
          ].map((p) => <article key={p.id} className="relative min-w-0 pt-3">
            <div aria-hidden="true" className="absolute left-6 top-0 h-6 w-24 rounded-t-lg border border-paper-line bg-folder-tab" />
            <GlassPanel className="relative flex h-full flex-col gap-6 border border-paper-line bg-paper px-6 py-7 sm:px-8">
              <header className="flex items-center gap-4">
                {'photo' in p && p.photo && <img src={p.photo} alt="" className="size-16 shrink-0 rounded-paper border-4 border-white object-cover shadow-paper" />}
                <div className="min-w-0">
                <h2 className="m-0 break-words font-hand text-4xl leading-tight text-brand-dark">{p.name}</h2>
                <span className="text-sm text-ink-secondary">{p.age} years old</span></div>
              </header>
              <dl className="m-0 grid gap-4 border-t border-paper-line pt-4">
                <div><dt className="text-xs font-medium text-ink-mute">Personality</dt>
                  <dd className="mx-0 mt-1 capitalize text-primary-press">{p.personality}</dd></div>
                <div><dt className="text-xs font-medium text-ink-mute">Symptoms</dt>
                  <dd className="mx-0 mt-1 whitespace-pre-line break-words text-ink">{p.symptoms}</dd></div>
              </dl>
            </GlassPanel>
          </article>)}
        </div>
      </section>}
    </main>
  </div>
}
