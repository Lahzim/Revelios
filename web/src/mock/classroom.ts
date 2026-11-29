import type { StudentProgress, Workspace } from '../api/classroom'

// UI examples only. These records never enter the student database or assessment pipeline.
export const DEMO_STUDENTS: Workspace['students'] = [
  { id: 'demo-alex', demo: true, display_name: 'Alex Morgan', sessions: 3, completed: 3, last_practice: '2026-11-28T16:30:00Z' },
  { id: 'demo-jordan', demo: true, display_name: 'Jordan Lee', sessions: 1, completed: 1, last_practice: '2026-11-28T14:00:00Z' },
]

type ExampleRating = [string, number, string]

function assessment(started_at: string, ended_at: string, ratings: ExampleRating[], strength: string, action: string) {
  const total = ratings.reduce((sum, [, score]) => sum + score, 0)
  return {
    started_at, ended_at, assessment_status: 'completed', grading_status: null,
    percentage: Math.round(total / (2 * ratings.length) * 100),
    strengths: [{ text: strength }], actions: [{ text: action }],
    criteria: ratings.map(([id, score, rationale]) => ({ id, score, rationale, status: 'rated' })),
  }
}

const alexResults = [
  assessment('2026-11-28T16:30:00Z', '2026-11-28T16:44:00Z', [
    ['opening', 2, 'Invited Sarah to describe what brought her in.'],
    ['symptom_history', 2, 'Clarified onset and what brings on the tightness.'],
    ['closure', 1, 'Summarized the history but left little time for questions.'],
  ], 'Gave Sarah time to describe her main concern.', 'Pause after the summary and invite a final question.'),
  assessment('2026-11-27T10:15:00Z', '2026-11-27T10:26:00Z', [
    ['opening', 2, 'Started with an open question.'],
    ['symptom_history', 1, 'Asked about timing but did not explore triggers.'],
    ['closure', 1, 'Checked understanding without summarizing the history.'],
  ], 'Allowed David to finish his opening account.', 'Follow up on what brings the symptom on.'),
  assessment('2026-11-26T13:45:00Z', '2026-11-26T13:57:00Z', [
    ['opening', 1, 'Introduced the interview before moving to closed questions.'],
    ['symptom_history', 1, 'Established the location but missed the onset.'],
    ['closure', 1, 'Ended politely without checking the summary.'],
  ], 'Used plain language with Robert.', 'Ask when the symptom first appeared.'),
]
const jordanResults = [
  assessment('2026-11-28T14:00:00Z', '2026-11-28T14:10:00Z', [
    ['opening', 2, 'Asked Sarah what was worrying her.'],
    ['symptom_history', 1, 'Explored onset but moved on before clarifying location.'],
    ['closure', 2, 'Summarized the account and invited corrections.'],
  ], 'Checked the summary against Sarah’s own account.', 'Clarify the location before moving to a new topic.'),
]

export function demoProgress(id: string): StudentProgress {
  const student = DEMO_STUDENTS.find((s) => s.id === id)!
  return {
    id, display_name: student.display_name, joined_at: '2026-11-25T08:00:00Z', demo: true,
    sessions: Array.from({ length: student.sessions }, (_, i) => ({
      id: id + '-' + i, patient_name: ['Sarah Carter', 'David Miller', 'Robert Hayes'][i],
      patient_age: [40, 60, 17][i],
      ...(id === 'demo-alex' ? alexResults : jordanResults)[i],
    })),
  }
}
