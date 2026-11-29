// What the persona (behaviour) changes about the face: the resting mood.
// Who the patient is (sex, age) comes from the case, see models.ts. The persona's default sex is
// only used when the case doesn't say (today's case file has an age but no sex field).

import type { AvatarMood } from './moods'
import type { Sex } from './models'

export interface AvatarPersona {
  restingMood: AvatarMood
  defaultSex: Sex
  /** How the patient shows distress when comfort is very low (personas/*.json "comfort.distress"). */
  distress: 'tearful' | 'angry'
}

// Keys are P2's persona ids (personas/*.json "id").
export const PERSONAS: Record<string, AvatarPersona> = {
  // Anxious and talkative → worried resting face.
  anxious_talker: { restingMood: 'worried', defaultSex: 'F', distress: 'tearful' }, // Sarah Carter (main 1d60a33: identity gender woman)
  // Reserved downplayer with dry humour → calm resting face (amusement comes from P2's tags).
  reserved_downplayer: { restingMood: 'neutral', defaultSex: 'M', distress: 'angry' },
  // Added on main by Hazem (PR #3). Both rest on a calm face; reactions come from P2's tags.
  friendly_sociable: { restingMood: 'neutral', defaultSex: 'M', distress: 'angry' },
  skeptical_questioning: { restingMood: 'neutral', defaultSex: 'M', distress: 'tearful' },
}

// Short aliases so P4 can also pass the persona file names ('anxious', 'reserved', ...).
const ALIASES: Record<string, string> = {
  anxious: 'anxious_talker',
  reserved: 'reserved_downplayer',
  friendly: 'friendly_sociable',
  skeptical: 'skeptical_questioning',
  // The patient ids the backend and P4's screens use since main 43db987 (engine/core.py PERSONAS).
  patient_01: 'reserved_downplayer',
  patient_02: 'anxious_talker',
  patient_03: 'friendly_sociable',
  patient_04: 'skeptical_questioning',
}

export function getPersona(id: string): AvatarPersona {
  return PERSONAS[id] ?? PERSONAS[ALIASES[id] ?? ''] ?? PERSONAS.anxious_talker
}
