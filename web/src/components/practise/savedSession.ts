import type { TranscriptLine } from '../../types'

// The .txt that Download writes and Find saved sessions reads: a title line, then one "Speaker: text" line per turn.
const TITLE = 'Revelios conversation · '

export interface SavedSession {
  patientName: string
  lines: TranscriptLine[]
}

export function toText({ patientName, lines }: SavedSession): string {
  const turns = lines
    .filter((l) => l.t !== 'live')
    .map((l) => `${l.role === 'patient' ? patientName : 'You'}: ${l.text.replace(/\s+/g, ' ').trim()}`)
  return `${TITLE}${patientName}\n\n${turns.join('\n')}\n`
}

// null when the text was not written by toText.
export function fromText(text: string): SavedSession | null {
  const [title, ...rest] = text.replace(/^﻿/, '').split(/\r?\n/)
  if (!title.startsWith(TITLE)) return null
  const patientName = title.slice(TITLE.length).trim()
  const lines = rest.flatMap((line): TranscriptLine[] => {
    if (line.startsWith('You: ')) return [{ role: 'student', text: line.slice(5), t: '' }]
    if (patientName && line.startsWith(`${patientName}: `)) return [{ role: 'patient', text: line.slice(patientName.length + 2), t: '' }]
    return []
  })
  return lines.length ? { patientName, lines } : null
}
