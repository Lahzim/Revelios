import { useEffect, useState } from 'react'
import { studentProgress, type StudentProgress as Progress } from '../../api/classroom'
import { demoProgress } from '../../mock/classroom'
import GlassPanel from '../ui/GlassPanel'

function time(value: string) {
  // Legacy SQLite timestamps are UTC even without an offset.
  return new Date(value.includes('T') ? value : value.replace(' ', 'T') + 'Z').toLocaleString()
}

export default function StudentProgress({ student }: {
  student: { id: string; display_name: string; demo?: boolean }
}) {
  const [data, setData] = useState<Progress | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setData(null)
    setError('')
    const request = student.demo ? Promise.resolve(demoProgress(student.id)) : studentProgress(student.id)
    request.then((result) => { if (active) setData(result) })
      .catch((e: Error) => { if (active) setError(e.message) })
    return () => { active = false }
  }, [student.id, student.demo])
  return <section className="flex flex-col gap-5" aria-label="Student progress">
    {error && <p role="alert" className="text-red-700">{error}</p>}
    {!data && !error && <p role="status">Loading student progress…</p>}
    {data && <>
      <div className="grid grid-cols-2 gap-4">
        <GlassPanel className="p-5"><div className="text-sm text-ink-secondary">Sessions started</div><div className="text-3xl">{data.sessions.length}</div></GlassPanel>
        <GlassPanel className="p-5"><div className="text-sm text-ink-secondary">Completed</div><div className="text-3xl">{data.sessions.filter((s) => s.ended_at).length}</div></GlassPanel>
      </div>
      <h3 className="m-0 text-xl font-medium">Session history</h3>
      {!data.sessions.length && <GlassPanel className="p-5 text-ink-secondary">This student has not started a session since joining your class.</GlassPanel>}
      {data.sessions.map((s) => <GlassPanel key={s.id} className="flex flex-col gap-3 p-5">
        <header className="flex flex-wrap items-center justify-between gap-3"><div>
          <h4 className="m-0 text-lg font-medium">{s.patient_name || 'Patient'}{s.patient_age != null && ' · ' + s.patient_age}</h4>
          <p className="mb-0 text-sm text-ink-secondary">{time(s.started_at)}</p>
        </div><span className="text-sm text-primary-press">{s.ended_at ? 'Completed' : 'In progress'}</span></header>
        <p className="m-0 text-sm text-ink-secondary">{s.percentage != null
          ? 'Formative assessment · ' + Math.round(s.percentage) + '%' + (s.grading_status ? ' · ' + s.grading_status.replaceAll('_', ' ') : '')
          : s.assessment_status ? 'Assessment · ' + s.assessment_status.replaceAll('_', ' ') : 'Assessment unavailable'}</p>
        {s.percentage != null && <progress aria-label="Assessment score" className="h-2 w-full accent-primary" max={100} value={s.percentage} />}
        {s.strengths.length > 0 && <div><h5 className="m-0 text-sm font-medium">Strengths</h5><ul className="my-2 pl-5">{s.strengths.map((item, i) => <li key={i}>{item.text}</li>)}</ul></div>}
        {s.actions.length > 0 && <div><h5 className="m-0 text-sm font-medium">Next steps</h5><ul className="my-2 pl-5">{s.actions.map((item, i) => <li key={i}>{item.text}</li>)}</ul></div>}
        {s.criteria.length > 0 && <details><summary className="cursor-pointer text-sm text-primary">Assessment details</summary>
          <dl className="grid gap-3 text-sm">{s.criteria.map((c) => <div key={c.id}>
            <dt className="font-medium capitalize">{c.id.replaceAll('_', ' ')} · {c.score == null ? c.status.replaceAll('_', ' ') : c.score + '/2'}</dt>
            <dd className="m-0 text-ink-secondary">{c.rationale}</dd>
          </div>)}</dl></details>}
      </GlassPanel>)}
    </>}
  </section>
}
