import type { ComfortHistory } from '../../api/feedback'

const reactions: Record<string, string> = {
  strong_support: 'Offered specific support or repaired a misstep',
  acknowledged_concern: 'Acknowledged a concern',
  explained_or_reassured: 'Offered an explanation or reassurance',
  repaired_exchange: 'Repaired a difficult exchange',
  considerate_delivery: 'The patient responded to a considerate tone',
  dismissed_concern: 'The patient reacted to a dismissed concern',
  pressured_patient: 'The patient felt pressured',
  hostile_language: 'The patient reacted to hostile language',
  dismissive_delivery: 'The patient reacted to a dismissive tone',
  direct_abuse: 'The patient reacted to a personal insult or threat',
}

export default function PatientComfort({ comfort, turnLabels, onShowTurn }: {
  comfort: ComfortHistory
  turnLabels: Record<number, number>
  onShowTurn: (id: number) => void
}) {
  return <section className="feedback-panel feedback-comfort" aria-labelledby="patient-comfort-heading">
    <div className="feedback-comfort-overview">
      <div>
        <h2 id="patient-comfort-heading">Patient comfort</h2>
        <p>Simulated patient reaction, separate from the practice grade.</p>
      </div>
      <dl className="feedback-comfort-levels">
        <div><dt>At the start</dt><dd>{comfort.start}<span> / 10</span></dd></div>
        <div><dt>{comfort.patient_left ? 'When the patient left' : 'At the end'}</dt><dd>{comfort.end}<span> / 10</span></dd></div>
      </dl>
    </div>
    <details className="feedback-comfort-timeline">
      <summary>Comfort timeline</summary>
      <div className="feedback-panel-body">
        {!comfort.changes.length && <p>No change in comfort was recorded.</p>}
        {!!comfort.changes.length && <ol className="m-0 list-none space-y-2 p-0">
          {comfort.changes.map(change => <li key={change.turn_id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <strong className="tabular-nums">{change.before} → {change.after}</strong>
            <span>{reactions[change.reaction] || 'Comfort changed'}{change.after === 2 ? ' · patient distressed' : ''}</span>
            {turnLabels[change.turn_id] && <button type="button" className="feedback-transcript-link" onClick={() => onShowTurn(change.turn_id)}>View turn {turnLabels[change.turn_id]}</button>}
          </li>)}
        </ol>}
        {comfort.unrated_turns > 0 && <p>{comfort.unrated_turns === 1 ? 'One turn could not update comfort.' : `${comfort.unrated_turns} turns could not update comfort.`}</p>}
      </div>
    </details>
  </section>
}
