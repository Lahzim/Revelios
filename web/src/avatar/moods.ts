// Patient moods: a small, fixed set built from FACS action units (see engine.ts). P2 sends free text
// (MoodEvent.tag); it is mapped here. Unknown text → the persona's resting mood.
//
// Intensity matters: worry about a cold and worry about a cancer result are the same mood at very
// different strengths. Intensity comes from P2 (0–1) or, failing that, from words in the tag
// ("slightly worried" → low, "very worried" → high).

export const AVATAR_MOODS = [
  'neutral', 'worried', 'anxious', 'astonished', 'sad', 'happy', 'relieved', 'uncomfortable', 'embarrassed',
  'pain', 'tired', 'frustrated', 'confused', 'thinking',
] as const
export type AvatarMood = (typeof AVATAR_MOODS)[number]

// Order matters: the first rule whose words appear in the tag wins.
const RULES: ReadonlyArray<readonly [AvatarMood, readonly string[]]> = [
  ['pain', ['pain', 'hurt', 'ache', 'aching', 'wince']],
  ['astonished', ['astonish', 'shock', 'surprise', 'stunned', 'disbelief', "can't believe", 'cannot believe']],
  ['anxious', ['anxious', 'anxiety', 'nervous', 'scared', 'afraid', 'fear', 'panic', 'frighten', 'terrified']],
  ['worried', ['worried', 'worry', 'concern', 'uneasy', 'tense']],
  ['embarrassed', ['embarrass', 'ashamed', 'shame', 'awkward', 'shy']],
  ['uncomfortable', ['uncomfortable', 'reluctant', 'evasive', 'disgust', 'uneasy about']],
  ['tired', ['tired', 'exhausted', 'sleepy', 'fatigue', 'weak', 'drained']],
  ['sad', ['sad', 'upset', 'hopeless', 'depress', 'devastated', 'grief', 'tearful']],
  ['frustrated', ['frustrat', 'annoyed', 'irritat', 'angry', 'impatient', 'defensive', 'offended']],
  ['thinking', ['thinking', 'recall', 'remember', 'hesitant', 'pondering', 'considering']],
  ['confused', ['confus', 'puzzl', "don't understand", 'unsure', 'unclear']],
  ['relieved', ['relieved', 'relief', 'reassured', 'calmer', 'grateful', 'thankful']],
  ['happy', ['happy', 'amused', 'joke', 'joking', 'laugh', 'humor', 'humour', 'smile', 'cheer', 'glad']],
  ['neutral', ['neutral', 'calm', 'ok', 'fine', 'guarded', 'reserved', 'flat']],
]

export function toAvatarMood(tag: string | null | undefined, fallback: AvatarMood): AvatarMood {
  if (!tag) return fallback
  const t = tag.trim().toLowerCase()
  if ((AVATAR_MOODS as readonly string[]).includes(t)) return t as AvatarMood
  for (const [mood, words] of RULES) {
    if (words.some((w) => t.includes(w))) return mood
  }
  return fallback
}

export const DEFAULT_INTENSITY = 0.6
const STRONG = ['very', 'really', 'extremely', 'deeply', 'terrified', 'devastated', 'panic', 'severe', 'overwhelm']
const MILD = ['slightly', 'a bit', 'a little', 'mild', 'somewhat', 'bit ', 'kind of', 'a touch']

/** 0–1. Explicit value from P2 wins; otherwise read "slightly"/"very" from the tag. */
export function moodIntensity(tag: string | null | undefined, explicit?: number | null): number {
  if (explicit != null && Number.isFinite(explicit)) return Math.max(0, Math.min(1, explicit))
  const t = (tag ?? '').toLowerCase()
  if (STRONG.some((w) => t.includes(w))) return 0.9
  if (MILD.some((w) => t.includes(w))) return 0.35
  return DEFAULT_INTENSITY
}
