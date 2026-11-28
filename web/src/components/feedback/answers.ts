import { useState } from 'react'

export interface Answers {
  diagnosis: string
  evidence: string // "Which answers point there?"
  well: string // "What went well?"
  differently: string // "What would you ask differently?"
  conf: number // 1-5
}

// Module-level so the answers survive switching between #finish and #feedback (the hash router has no store).
const EMPTY: Answers = { diagnosis: '', evidence: '', well: '', differently: '', conf: 3 }
const saved: Answers = { ...EMPTY }

// Entering the Practise room starts a new session, so the previous session's answers must not carry over.
window.addEventListener('hashchange', () => {
  if (window.location.hash === '#practise') Object.assign(saved, EMPTY)
})

export function getAnswers(): Answers { return { ...saved } }
export function resetAnswers(): void { Object.assign(saved, { diagnosis: '', evidence: '', well: '', differently: '', conf: 3 }) }

export function useAnswers(): [Answers, (patch: Partial<Answers>) => void] {
  const [a, setA] = useState(saved)
  return [
    a,
    (patch) => {
      Object.assign(saved, patch)
      setA({ ...saved })
    },
  ]
}
