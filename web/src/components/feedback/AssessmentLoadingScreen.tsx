import { useState } from 'react'
import type { ProcessingStatus } from '../../api/feedback'
import Button from '../ui/Button'
import AssessmentOrbit from './AssessmentOrbit'
import './assessment-loading.css'

const stages = [
  { id: 'integrity', label: 'Integrity', orbit: '01 / Transcript', headline: 'Verifying interview transcript', detail: 'Checking the saved turns and patient case context.' },
  { id: 'grading', label: 'Grading', orbit: '02 / Rubric', headline: 'Scoring against the clinical rubric', detail: 'Matching what you demonstrated to the communication, history-taking, and closure criteria.' },
  { id: 'review', label: 'Review', orbit: '03 / Evidence', headline: 'Cross-checking evidence and scores', detail: 'Reviewing the proposed scores and their transcript evidence.' },
] as const

const sections = ['Communication', 'History-taking', 'Synthesis and closure']

export default function AssessmentLoadingScreen({ status, submitting = false, patient }: {
  status?: ProcessingStatus | null
  submitting?: boolean
  patient?: string
}) {
  const [paused, setPaused] = useState(false)
  const current = status?.state === 'running' ? stages.find(stage => stage.id === status.stage) : undefined
  const complete = stages.filter(stage => status?.completed_stages.includes(stage.id))
  const openingFeedback = status?.terminal || (!submitting && !current)
  const headline = current?.headline ?? (openingFeedback ? 'Loading your saved feedback' : 'Preparing your assessment')
  const detail = current?.detail ?? (openingFeedback ? 'Retrieving the saved result and its transcript evidence.' : 'Sending your saved transcript and reflection for assessment.')
  const cardState = openingFeedback ? 'Loading' : current?.id === 'grading' ? 'Evaluating' : current?.id === 'review' ? 'In review' : 'Queued'

  return <main className="assessment-loading assessment-canvas" data-paused={paused}>
    <div className="assessment-loading-content">
      <header className="assessment-loading-header">
        <span>Revelios</span>
        {!submitting && <Button variant="secondary" to="choose">Choose another patient</Button>}
      </header>
      <div className="assessment-loading-title">
        <p>Your interview assessment</p>
        <h1>{openingFeedback ? 'Opening feedback' : 'Assessing interview'}</h1>
        {patient && <p className="assessment-loading-patient">{patient}</p>}
      </div>
      <section className="assessment-loading-panel" aria-label="Assessment progress">
        <div className="assessment-loading-beam" aria-hidden="true"><span /></div>
        <AssessmentOrbit label={current?.orbit ?? (openingFeedback ? 'Feedback' : 'Preparing')} />
        <div className="assessment-loading-progress">
          <div className="assessment-loading-stage" role="status" aria-atomic="true">
            <h2>{headline}</h2>
            {!!status && <span>{complete.length} of {stages.length} stages complete</span>}
            <p>{detail}</p>
          </div>
          <ol className="assessment-loading-steps" aria-label="Assessment stages">
            {stages.map((stage, index) => {
              const state = complete.includes(stage) ? 'done' : current?.id === stage.id ? 'active' : 'queued'
              return <li key={stage.id} data-state={state} aria-current={state === 'active' ? 'step' : undefined}>
                <div><span aria-hidden="true">{state === 'done' ? '✓' : index + 1}</span>{stage.label}
                  {state === 'done' && <span className="sr-only"> complete</span>}</div>
                <div className="assessment-loading-track" aria-hidden="true"><i /></div>
              </li>
            })}
          </ol>
          <p className="assessment-loading-context">Grades reflect saved transcript evidence and the interview rubric.</p>
        </div>
      </section>
      <section className="assessment-loading-preview" aria-labelledby="assessment-loading-section-title">
        <h2 id="assessment-loading-section-title">Section grades</h2>
        <p>Percentages and evidence appear when feedback is ready.</p>
        <div className="assessment-loading-cards">
          {sections.map(title => <article key={title} data-active={current?.id === 'grading'}>
            <span>{cardState}</span>
            <h3>{title}</h3>
            <div className="assessment-loading-shimmer" aria-hidden="true" />
          </article>)}
        </div>
      </section>
      <button className="assessment-loading-motion" type="button" onClick={() => setPaused(value => !value)}>
        {paused ? 'Resume animations' : 'Pause animations'}
      </button>
    </div>
  </main>
}
