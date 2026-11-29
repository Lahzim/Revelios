import { useEffect, useState } from 'react'
import { localStudentId, readSelection } from '../../api/patients'
import Button from '../ui/Button'

type Entry = { session_id: string; status?: string; mock?: boolean }

const label = (e: Entry) =>
  e.mock ? 'Demo, no score' : e.status === 'assessed' ? 'Scored' : e.status === 'needs_review' ? 'Needs review' : 'No reliable score'

// Progress from GET /students/{id}/progress. The backend reports no topic coverage for assessed interviews,
// so this counts interviews only and never shows a topic total.
export default function SessionProgress({ sessionId }: { sessionId?: string }) {
  const [history, setHistory] = useState<Entry[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const abort = new AbortController()
    const load = async () => {
      try {
        const res = await fetch(`/api/students/${encodeURIComponent(localStudentId())}/progress`, {
          headers: { 'X-Medlearn-Token': readSelection()?.accessToken || '' },
          signal: AbortSignal.any([abort.signal, AbortSignal.timeout(15000)]),
        })
        const data = await res.json()
        if (!res.ok || !Array.isArray(data.history)) throw Error(`Request failed (HTTP ${res.status})`)
        setHistory(data.history)
      } catch {
        if (!abort.signal.aborted) setFailed(true)
      }
    }
    void load()
    return () => abort.abort()
  }, [attempt])

  const total = history?.length ?? 0
  const scored = history?.filter((e) => !e.mock && e.status === 'assessed').length ?? 0

  return (
    <section aria-label="Your progress" className="glass flex flex-col gap-3 rounded-card p-6">
      <h2 className="m-0 text-[20px] font-light tracking-[-0.2px]">Your progress</h2>
      {failed ? (
        <>
          <p role="alert" className="m-0">Your progress could not be loaded. Your feedback is not affected.</p>
          <Button variant="secondary" className="self-start" onClick={() => { setFailed(false); setAttempt(attempt + 1) }}>
            Try again
          </Button>
        </>
      ) : !history ? (
        <p role="status" className="m-0 text-ink-secondary">Loading your progress…</p>
      ) : (
        <>
          <p className="m-0">
            {total} {total === 1 ? 'interview' : 'interviews'} finished, {scored} with a reliable score.
          </p>
          <ol className="m-0 flex list-none flex-wrap gap-2 p-0">
            {history.map((e, i) => {
              const current = e.session_id === sessionId
              return (
                <li
                  key={e.session_id}
                  aria-current={current || undefined}
                  className={`rounded-full border px-3.5 py-1.5 text-[14px] ${current ? 'border-pale bg-pale-soft text-primary-press' : 'border-hairline bg-white text-ink-secondary'}`}
                >
                  {i + 1}. {label(e)}
                  {current && ' (this one)'}
                </li>
              )
            })}
          </ol>
          <p className="m-0 text-[14px] text-ink-secondary">Topic coverage is not measured yet, so this counts interviews only.</p>
        </>
      )}
    </section>
  )
}
