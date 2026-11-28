import Button from '../components/ui/Button'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'

type Criterion = { status?: string; score?: number | null; rationale?: string }
type Result = { patientName?: string; report: { status?: string; feedback?: string; transcript_complete?: boolean | null; reason_codes?: string[]; criteria?: Record<string, Criterion> } }
function readResult(): Result | null {
  try { const result = JSON.parse(sessionStorage.getItem('medlearn-assessment-report') || 'null') as Result | null; return result?.report ? result : null } catch { return null }
}

export default function FeedbackScreen() {
  const result = readResult()
  if (!result) return <main className="p-8"><p>No assessment is available for this session.</p><Button to="choose">Choose a patient</Button></main>
  const report = result.report
  return <main className="relative min-h-screen overflow-hidden">
    <MeshBackground {...MESH.feedback} />
    <div className="relative mx-auto flex max-w-[900px] flex-col gap-5 px-6 py-10">
      <span className="text-xl font-medium">Revelios</span>
      <h1 className="m-0 text-4xl font-light">Interview feedback</h1>
      <p className="m-0 text-ink-secondary">{result.patientName || 'Patient'}</p>
      <section className="glass rounded-card p-6">
        <p>{report.feedback || (report.status === 'assessed' ? 'Assessment completed.' : 'Assessment requires review.')}</p>
        {report.transcript_complete === false && <p>Some transcript material may be incomplete; interpret the assessment accordingly.</p>}
        {report.status !== 'assessed' && <p>Reliable scores are not available for this interview.</p>}
        {!!report.reason_codes?.length && <p className="text-sm text-ink-secondary">Reason: {report.reason_codes.map((x) => x.replaceAll('_', ' ')).join(', ')}.</p>}
      </section>
      {report.criteria && Object.entries(report.criteria).map(([id, criterion]) => <section key={id} className="glass rounded-card p-5"><h2 className="m-0 text-lg">{id.replaceAll('_', ' ')}</h2><p>{criterion.rationale || 'No reliable assessment available.'}</p>{criterion.status === 'rated' && typeof criterion.score === 'number' && <p>Score: {criterion.score}</p>}</section>)}
      <Button to="choose" className="self-start">Choose another patient</Button>
    </div>
  </main>
}
