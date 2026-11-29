import type { PatientField, PatientFile } from '../types'

// Copied verbatim from design-ref D-ChoosePatient / D-Practise. [P2] placeholders stay until P2's case
// file lands (CLAUDE.md rule 12: no invented medical facts).

// Symptoms before / after the "pc" unlock (D-Practise).
export const SYMPTOMS_HIDDEN = 'find out in the conversation'
export const SYMPTOMS_UNLOCKED = 'Chest tightness, mostly on stairs'

export function klausFields(pcUnlocked = false): PatientField[] {
  return [
    { k: 'Name', v: 'Klaus [surname · P2]' },
    { k: 'Age', v: '58' },
    { k: 'Phone', v: '+49 89 0000 0158 (sample)' },
    { k: 'Occupation', v: 'Truck driver' },
    pcUnlocked ? { k: 'Symptoms', v: SYMPTOMS_UNLOCKED } : { k: 'Symptoms', v: SYMPTOMS_HIDDEN, placeholder: true },
    { k: 'Past appointments', v: '[from case file · P2]', placeholder: true },
  ]
}

export const KLAUS: PatientFile = {
  id: 'klaus',
  no: 'No. 0158',
  name: 'Klaus',
  sub: '58 · Truck driver',
  locked: false,
  fields: klausFields(),
}

// Header line in Practise / Feedback.
export const KLAUS_LINE = 'David Miller, 60 · bookkeeper'

// The ChoosePatient pile, in design order.
export const PILE: PatientFile[] = [
  KLAUS,
  {
    id: 'anx',
    no: 'No. 0231',
    name: '[Name]',
    sub: '[Age] · [Occupation] · from P2',
    locked: false,
    fields: [
      { k: 'Name', v: '[P2]', placeholder: true },
      { k: 'Age', v: '[P2]', placeholder: true },
      { k: 'Phone', v: '[sample number]', placeholder: true },
      { k: 'Occupation', v: '[P2]', placeholder: true },
      { k: 'Symptoms', v: SYMPTOMS_HIDDEN, placeholder: true },
      { k: 'Past appointments', v: '[from case file · P2]', placeholder: true },
    ],
  },
  { id: 'p3', no: 'Soon', name: 'Third patient', sub: 'Coming soon', locked: true, fields: [] },
  { id: 'sup', no: 'New', name: 'From your supervisor', sub: 'Appears when created', locked: true, fields: [] },
]
