import { useState } from 'react';
import type { Card, Grading, Report, Resource } from '../api/assessment';
import { criterionPractice } from './feedback/criterionPractice';

interface Props {
  grading: Grading;
  report: Report | null;
  cards: Record<string, Card>;
  sources: Record<string, Resource>;
  onShowTurn: (id: number) => void;
  turnLabels?: Record<number, number>;
  presentation?: 'feedback' | 'lab';
}

const percent = (value: number | null | undefined) => value == null ? 'Unavailable' : `${value}%`;
const readable = (value: string) => value.replaceAll('_', ' ');

export default function AssessmentGrades({ grading, report, cards, sources, onShowTurn, turnLabels, presentation = 'lab' }: Props) {
  const feedback = presentation === 'feedback';
  const provisional = grading.status === 'provisional';
  const [selected, setSelected] = useState('communication');
  const section = grading.sections.find(item => item.id === selected) || grading.sections[0];
  const renderCriterion = (id: string, index: number) => {
    const card = cards[id];
    const rating = report?.criteria[id];
    const score = grading.criterion_percentages[id];
    const available = score != null;
    const na = grading.criterion_statuses[id] === 'not_applicable';
    const fallback = grading.criterion_defaults?.[id];
    const practice = fallback != null || (score != null && score < 100) ? criterionPractice(id, card?.anchors[2]) : null;
    let assessmentNote = rating?.rationale;
    if (!available) {
      if (fallback != null) assessmentNote = `The assessment could not confirm this score. It uses the ${fallback}% default in the provisional grade.`;
      else if (na) assessmentNote = rating?.rationale || 'This criterion did not apply to the interview.';
      else if (report?.reason_codes.includes('review_flagged')) assessmentNote = 'Automated review withheld this score.';
      else if (rating?.status === 'unable_to_assess') assessmentNote = 'Reliable evidence is unavailable for this criterion.';
      else assessmentNote = 'This criterion has no supported grade.';
    }
    return <details className="criterion-dive" key={id} open={index === 0}>
      <summary><span>{card?.scope || readable(id)}</span><strong data-state={available && !na ? 'scored' : 'unrated'}>{na ? (available ? '0% · Not applicable' : 'Not applicable') : available ? `${score}%` : fallback != null ? `${fallback}% · Default` : 'Grade unavailable'}</strong></summary>
      <div className="criterion-body">
        <p>{card?.observable}</p>
        <h4>{na || fallback != null || (feedback && !available) ? 'Assessment note' : 'Why this score'}</h4>
        <p>{assessmentNote}{na && available ? ' This criterion counts as zero in the section grade.' : ''}</p>
        {available && rating?.score != null && <p className="matched-anchor"><strong>Rubric anchor:</strong> {card?.anchors[rating.score]}</p>}
        {available && !!rating?.evidence.length && <><h4>Evidence from the interview</h4>{rating.evidence.map((ref, i) => <button className="quote" key={i} onClick={() => onShowTurn(ref.turn_id)}>“{ref.quote}”<small>Open transcript · Turn {turnLabels?.[ref.turn_id] ?? ref.turn_id}</small></button>)}</>}
        {available && report?.strengths.filter(item => item.criterion === id).map((item, i) => <div className="dive-feedback" key={`strength-${i}`}><h4>What went well</h4><p>{item.text}</p></div>)}
        {practice && <div className="dive-practice">
          <h4>How to improve</h4>
          <p>{practice.advice}</p>
          {practice.example && <blockquote><strong>Example wording</strong><p>“{practice.example}”</p></blockquote>}
        </div>}
        {available && report?.actions.filter(item => item.criterion === id).map((item, i) => <div className="dive-feedback" key={`action-${i}`}><h4>{practice ? 'From your assessment' : 'How to improve'}</h4><p>{item.text}</p></div>)}
        <details className="dive-rubric"><summary>Rubric and sources</summary>
          <ol className="anchors" start={0}>{card?.anchors.map((anchor, i) => <li className={available && rating?.score === i ? 'current-anchor' : ''} key={i}>{i * 50}% · {anchor}</li>)}</ol>
          <p>{card?.applicability}</p><p className="subtle">Withhold when: {card?.abstain_when}</p>
          {card?.source_ids.map(sourceId => {
            const source = sources[sourceId];
            return source ? <article className="dive-source" key={sourceId}>
              <a href={source.url} target="_blank" rel="noreferrer">{source.title} ↗</a>
              <p>{source.summary}</p><p className="scope">{source.scope_limits}</p><small>{source.locator} · {source.version}</small>
            </article> : <p key={sourceId}>{readable(sourceId)}</p>;
          })}
        </details>
      </div>
    </details>;
  };
  return <div className="assessment-grades">
    <div className="grades-heading"><div>{feedback ? <h2>Section breakdown</h2> : <h3>Section grades</h3>}<p>{feedback ? 'Select a section to see its criteria and supporting transcript.' : 'Explore the evidence behind each percentage.'}</p></div>{!feedback && <span>Fixed weights · 100% total</span>}</div>
    <div className="section-grades" aria-label="Assessment sections">
      {grading.sections.map(item => <button key={item.id} className={`section-grade ${section?.id === item.id ? 'selected' : ''}`} aria-pressed={section?.id === item.id} aria-controls="section-deep-dive" onClick={() => setSelected(item.id)}>
        <span className="section-weight">{item.weight}% of final grade</span><span className="section-title">{item.title}</span>
        <strong data-state={item.percentage === null ? 'unrated' : 'scored'}>{item.status === 'not_applicable' ? 'Not applicable' : percent(item.percentage)}</strong>
        {feedback && item.percentage !== null && <span className="feedback-section-meter" aria-hidden="true"><span style={{ width: `${item.percentage}%` }} /></span>}
        {item.status === 'provisional' && <span className="feedback-provisional">Provisional section grade</span>}
        <span>{item.rated_count} of {item.applicable_count} applicable criteria graded{grading.not_applicable_counts_as_zero && item.not_applicable_count > 0 ? ` · ${item.not_applicable_count} not applicable at 0%` : ''}</span>{!feedback && item.status === 'partial' && <span>{item.reason}</span>}<span className="section-link">{feedback && section?.id === item.id ? 'Viewing section' : 'Explore section →'}</span>
      </button>)}
    </div>
    {section && <section className="section-deep-dive" id="section-deep-dive" aria-label={`${section.title} deep dive`}>
      <div className="dive-heading"><h3>{section.title}</h3><span>{section.weight}% of final grade</span></div>
      {(!feedback || section.percentage === null || section.status === 'provisional') && <p className="inline-note">{section.reason}</p>}
      {section.criterion_ids.map(renderCriterion)}
    </section>}
    {!!grading.unweighted_criteria.length && <section className="additional-criteria"><h3>Additional feedback</h3><p className="subtle">These criteria are outside the three weighted sections.</p>{grading.unweighted_criteria.map(renderCriterion)}</section>}
    {!!grading.unmapped_criteria.length && <p className="inline-note">{provisional ? 'The provisional grade uses the weighted sections. Some rubric criteria have no section mapping.' : 'Some rubric criteria have no section mapping. The final grade is withheld.'}</p>}
    {!!report?.actions.length && <div className="next-steps"><h3>Your next steps</h3><ul>{report.actions.map((action, i) => <li key={i}>{action.text}</li>)}</ul></div>}
    {!feedback && <section className={`final-grade ${grading.percentage === null ? 'grade-unavailable' : ''}`} aria-label="Final overall grade">
      <div><h3>Final overall grade</h3><p>Practice score for this interview</p><p className="grade-formula">{grading.formula}</p></div>
      <strong>{grading.percentage === null ? 'Grade unavailable' : `${grading.percentage}%`}</strong>
      <p className="grade-reason">{grading.reason}</p>
    </section>}
  </div>;
}
