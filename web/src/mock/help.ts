import type { HelpStep, TechniqueTip } from '../types'

// D-Practise Help sheet, verbatim.

export const HELP_TITLE = 'How to practice'

export const HELP_STEPS: HelpStep[] = [
  { n: '01', text: 'Hold the button and talk.' },
  { n: '02', text: 'Ask well — your notes fill in.' },
  { n: '03', text: 'Diagnose & finish.' },
]

export const TECHNIQUE_TIPS: TechniqueTip[] = [
  { title: 'Start open', weak: 'Do you have chest pain?', strong: 'What brings you in today?' },
  { title: 'Pick up the cue', weak: 'OK. Anything else?', strong: 'You said “nothing” — what does it feel like?' },
  { title: 'One at a time', weak: 'Do you smoke or drink?', strong: 'Do you smoke? … And alcohol?' },
  { title: 'Make it concrete', weak: 'OK, now and then.', strong: 'How many on a usual day?' },
]
