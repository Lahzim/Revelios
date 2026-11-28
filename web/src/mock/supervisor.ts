import type { ReviewLine, StudentRow, TutorSection } from '../types'

// D-Supervisor, verbatim. [Student name] rows and "—%" scores are design placeholders.

export const SECTIONS_TOTAL = 8

export const STUDENTS: StudentRow[] = [
  { name: 'Lena', year: 'Year 3', sessions: '1', last: 'Klaus, 58', explored: 2 },
  { name: '[Student name]', year: '[Year]', sessions: '—', last: '—', explored: 0 },
  { name: '[Student name]', year: '[Year]', sessions: '—', last: '—', explored: 0 },
]

// Session review excerpt; the student's name comes from the selected row.
export const REVIEW_LINES: ReviewLine[] = [
  { n: '03', role: 'student', text: 'What does ‘nothing’ feel like?' },
  { n: '04', role: 'patient', text: 'A tightness in my chest. Mostly on the stairs at the depot.' },
  { n: '05', role: 'student', text: 'Do you smoke?' },
  { n: '06', role: 'patient', text: 'Now and then.' },
]

// Recording waveform (40 bars, px).
export const REVIEW_WAVE = [8, 14, 22, 30, 18, 10, 24, 32, 20, 12, 8, 16, 26, 18, 10, 6, 12, 22, 28, 16, 10, 20, 30, 24, 14, 8, 18, 26, 14, 8, 6, 12, 20, 16, 10, 22, 18, 12, 8, 6]

export const TUTOR_SECTIONS: TutorSection[] = [
  { label: 'Communication', score: '—%', good: 'picked up the patient’s cue (turn 3 → 4).', gap: 'moved on after a vague answer on smoking (turn 6).' },
  { label: 'History-taking', score: '—%', good: 'got a first symptom description in the patient’s words (turn 4).', gap: 'onset, duration and relevant history not explored yet.' },
  { label: 'Synthesis', score: 'n/a', good: 'not assessed — no summary in this interview.', gap: 'close with a summary and invite corrections.' },
]

export const STUDENT_REFLECTION = 'Student reflection: [from the 3 reflection answers]'
export const COMMENT_PLACEHOLDER = 'e.g. Good cue pick-up. Next: quantify smoking.'
