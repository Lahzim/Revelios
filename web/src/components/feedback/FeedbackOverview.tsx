import type { CSSProperties } from 'react'
import type { FeedbackView } from '../../api/feedback'

const points = new Intl.NumberFormat('en', { maximumFractionDigits: 2 })

export default function FeedbackOverview({ view }: { view: FeedbackView }) {
  const { grading } = view
  const score = grading.percentage
  const provisional = grading.status === 'provisional'
  const missing = grading.sections.filter(section => section.percentage === null)
  const hasSectionGrades = missing.length < grading.sections.length
  const unavailableMessage = view.mock || !hasSectionGrades
    ? view.processing?.message || grading.reason
    : missing.length
      ? `The overall grade needs a score for ${missing.map(section => section.title.toLowerCase()).join(' and ')}. You can review the available scores below.`
      : grading.reason

  return (
    <div className="feedback-overview">
      <section className="feedback-score-panel" aria-labelledby="feedback-overall-title">
        <div className="feedback-score-copy">
          <span className="feedback-score-label">{provisional ? 'Provisional practice grade' : 'Practice assessment'}</span>
          <h2 id="feedback-overall-title">Overall grade</h2>
          <p>{provisional ? grading.reason : score === null ? unavailableMessage : 'Your section scores are combined using their weights. Review the evidence below to see what went well and what to practise next.'}</p>
        </div>
        <div className={`feedback-score-ring${score === null ? ' feedback-score-ring--unavailable' : ''}`}
          style={score === null ? undefined : { '--score-fill': `${score}%` } as CSSProperties}>
          <div className="feedback-score-center">
            {score === null ? <strong className="feedback-score-unavailable">Unavailable</strong> : <><strong>{score}<span>%</span></strong><span className="feedback-score-caption">{provisional ? 'Provisional score' : 'Weighted score'}</span></>}
          </div>
        </div>
      </section>
      <section className="feedback-calculation" aria-labelledby="feedback-weight-title">
        <h2 id="feedback-weight-title">How it adds up</h2>
        <table>
          <thead><tr><th scope="col">Section</th><th scope="col">Weight</th><th scope="col">Points</th></tr></thead>
          <tbody>{grading.sections.map(section => (
            <tr key={section.id}>
              <th scope="row">{section.title}</th>
              <td>{section.weight}%</td>
              <td>{section.contribution === null ? <span aria-label="Unavailable">—</span> : points.format(section.contribution)}</td>
            </tr>
          ))}</tbody>
        </table>
        <p>Points are the section score multiplied by its weight. The total is rounded at the end.</p>
      </section>
    </div>
  )
}
