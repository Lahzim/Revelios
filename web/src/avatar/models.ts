// The 6 standard patient profiles: young (teen look, used for anyone under 20), adult (30s–50s) and
// elderly, each female and male.
// The case patient David Miller, 56 → adult-M. Models are VRM 1.0 files made with VRM Avatar Maker
// (https://avatars.somanyrooms.com/, CC0 assets). To change a face: export a new VRM there and
// replace the file. No code change.

import teenF from './assets/patient-teen-F.vrm?url'
import teenM from './assets/patient-teen-M.vrm?url'
import adultF from './assets/patient-adult-F.vrm?url'
import adultM from './assets/patient-adult-M.vrm?url'
import elderlyF from './assets/patient-elderly-F.vrm?url'
import elderlyM from './assets/patient-elderly-M.vrm?url'

export type Sex = 'F' | 'M'
export type AgeBand = 'teen' | 'adult' | 'elderly' // <20 · 20–59 · 60+

export interface ModelSlot {
  url: string
  /** Colours for the 2D fallback face. */
  skin: string
  hair: string
}

export const SLOTS: Record<Sex, Record<AgeBand, ModelSlot>> = {
  F: {
    teen: { url: teenF, skin: '#ebc3a5', hair: '#a8834a' },
    adult: { url: adultF, skin: '#e8bfa2', hair: '#3a2619' },
    elderly: { url: elderlyF, skin: '#d7aa8c', hair: '#bab5af' },
  },
  M: {
    teen: { url: teenM, skin: '#ddb293', hair: '#a88450' },
    adult: { url: adultM, skin: '#d5a586', hair: '#3b2c22' },
    elderly: { url: elderlyM, skin: '#efcdb5', hair: '#cfcbc6' },
  },
}

export function ageBand(age: number | null | undefined): AgeBand {
  if (age == null || !Number.isFinite(age)) return 'adult'
  if (age < 20) return 'teen' // children use the teen models (decided 18:10)
  if (age < 60) return 'adult'
  return 'elderly'
}

/** Accepts "F", "M", "female", "male", "woman", "man" (any case). Anything else → null. */
export function normSex(sex: string | null | undefined): Sex | null {
  const s = (sex ?? '').trim().toLowerCase()
  if (['f', 'female', 'woman', 'w'].includes(s)) return 'F'
  if (['m', 'male', 'man'].includes(s)) return 'M'
  return null
}

export function slotKey(sex: Sex, band: AgeBand): string {
  return `${sex}-${band}`
}

// One download per model file, shared by preloadAvatar() and the engine (no second request, no
// revalidation round trip). A failed download is dropped from the cache so the next try refetches.
const bytes = new Map<string, Promise<ArrayBuffer>>()
export function modelBytes(url: string): Promise<ArrayBuffer> {
  let p = bytes.get(url)
  if (!p) {
    p = fetch(url).then((r) => {
      if (!r.ok) throw new Error(`Model download failed (${r.status}): ${url}`)
      return r.arrayBuffer()
    })
    p.catch(() => bytes.delete(url))
    bytes.set(url, p)
  }
  return p
}
