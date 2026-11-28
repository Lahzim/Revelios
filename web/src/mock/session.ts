import type { SessionUnlock, TranscriptLine } from '../types'

// D-Practise conversation, verbatim. role "student" = the user (shown as "You"), "patient" = Klaus.

export const STUDENT = { name: 'Lena', year: 3 }

export const TRANSCRIPT: TranscriptLine[] = [
  { role: 'student', text: 'Hello, I’m Lena, a medical student. What brings you in today?', t: '00:02' },
  { role: 'patient', text: 'Honestly, it’s probably nothing. My wife made me come.', t: '00:07' },
  { role: 'student', text: 'What does ‘nothing’ feel like?', t: '00:15' },
  { role: 'patient', text: 'A tightness in my chest. Mostly on the stairs at the depot.', t: '00:19', unlock: 'pc' },
  { role: 'student', text: 'Do you smoke?', t: '00:31' },
  { role: 'patient', text: 'Now and then.', t: '00:33', unlock: 'sm' },
]

export const UNLOCKS: Record<string, SessionUnlock> = {
  pc: { id: 'pc', label: 'Presenting complaint', stage: 'partial', value: 'Tightness in the chest, mostly on stairs' },
  sm: { id: 'sm', label: 'Smoking', stage: 'vague', value: '“Now and then”' },
}
