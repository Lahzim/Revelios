import { useState } from 'react'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import SessionReview from '../components/supervisor/SessionReview'
import SideRail from '../components/supervisor/SideRail'
import StudentsTable from '../components/supervisor/StudentsTable'
import TutorFeedback from '../components/supervisor/TutorFeedback'
import { STUDENTS } from '../mock/supervisor'

// Rebuilt from web/design-ref/D-Supervisor.dc.html. Mock data only.
export default function SupervisorScreen() {
  const [open, setOpen] = useState(true)
  const [sel, setSel] = useState(0)
  const [tab, setTab] = useState(0)
  const [comment, setComment] = useState('')
  const name = STUDENTS[sel].name
  return (
    <div className="relative flex min-h-screen overflow-hidden leading-[normal]">
      <MeshBackground {...MESH.supervisor} />
      <SideRail open={open} onToggle={() => setOpen(!open)} />
      <main className="relative box-border flex min-w-0 flex-1 flex-col gap-[22px] px-9 py-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h1 className="m-0 text-[48px] font-light tracking-[-0.96px]">My students</h1>
          <span className="text-sm text-ink-secondary">Only sessions students chose to share.</span>
        </div>
        <StudentsTable
          sel={sel}
          onSelect={(i) => {
            setSel(i)
            setComment('')
          }}
        />
        <section className="flex flex-wrap items-stretch gap-5">
          <SessionReview name={name} sel={sel} />
          <TutorFeedback name={name} tab={tab} onTab={setTab} comment={comment} onComment={setComment} />
        </section>
      </main>
    </div>
  )
}
