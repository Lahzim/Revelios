import type { MockReport } from '../types'

// D-Feedback, verbatim. Missed items are placeholders until P2's case file / P3's grader fill them.

export const REPORT: MockReport = {
  chip: 'Assessment · tutor agent',
  headline: 'Good opening. Two topics found, more still hidden.',
  covered: [
    {
      k: 'Presenting complaint',
      tag: 'partial',
      tone: 'pale',
      quote: 'A tightness in my chest. Mostly on the stairs at the depot.',
      ctx: [
        { n: 3, role: 'student', text: 'What does ‘nothing’ feel like?' },
        { n: 4, role: 'patient', text: 'A tightness in my chest. Mostly on the stairs at the depot.' },
      ],
      note: 'You picked up his cue — that is what opened this topic.',
    },
    {
      k: 'Smoking',
      tag: 'needs review',
      tone: 'cream',
      quote: 'Now and then.',
      ctx: [
        { n: 5, role: 'student', text: 'Do you smoke?' },
        { n: 6, role: 'patient', text: 'Now and then.' },
      ],
      note: 'The topic came up, but the answer is vague: it may not count as covered.',
    },
  ],
  missed: ['[Key fact 1 · from case file]', '[Key fact 2 · from case file]', '[Key fact 3 · from case file]'],
  missedHint: '[from the case file · P2]', // "A question that would have opened it: ..."
  wentWell: {
    text: 'You asked an open question and picked up his cue — he called it “nothing”, you asked what “nothing” feels like.',
    weak: 'OK. Anything else?',
    strong: 'You said “nothing” — what does it feel like?',
  },
  tryNext: {
    text: 'When an answer stays vague (“now and then”), ask for amount and frequency before moving on.',
    weak: 'OK, now and then.',
    strong: 'How many on a usual day?',
  },
  tutorAnswers: [
    { q: 'Why is “now and then” vague?', a: 'It names no amount and no time frame. Ask: “How many on a usual day, and since when?”' },
    { q: 'How do I open sensitive topics?', a: 'Say why you ask and that you ask everyone, then ask one neutral, open question.' },
    { q: 'What should I ask first next time?', a: 'Start open, then follow the patient’s own words before switching topic.' },
  ],
  explored: 2,
  total: 8,
  sections: [
    { k: 'Presenting complaint', note: 'Covered (partial) at turn 4.', done: true },
    { k: 'Onset & character', note: 'Not asked yet — try it next session.', done: false },
    { k: 'Past medical history', note: 'Not asked yet.', done: false },
    { k: 'Medication', note: 'Not asked yet.', done: false },
    { k: 'Allergies', note: 'Not asked yet.', done: false },
    { k: 'Social · smoking', note: 'Came up at turn 6, answer still vague.', done: true },
    { k: 'Social · alcohol', note: 'Not asked yet.', done: false },
    { k: 'Family history', note: 'Not asked yet.', done: false },
  ],
}
