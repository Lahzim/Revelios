import type { PatientFile } from '../types'

export const PATIENTS: PatientFile[] = [
  { id: 'patient_01', no: 'Patient 01', name: 'David Miller', sub: '56', locked: false, fields: [] },
  { id: 'patient_02', no: 'Patient 02', name: 'James Carter', sub: '61', locked: false, fields: [] },
  { id: 'patient_03', no: 'Patient 03', name: 'Michael Bennett', sub: '52', locked: false, fields: [] },
  { id: 'patient_04', no: 'Patient 04', name: 'Robert Hayes', sub: '64', locked: false, fields: [] },
].map((p) => ({ ...p, fields: [{ k: 'Name', v: p.name }, { k: 'Age', v: p.sub }, { k: 'Symptoms', v: 'Find out in the conversation', placeholder: true }] }))

const STUDENT_KEY = 'medlearn-local-student-id'
export function localStudentId(): string {
  let id = localStorage.getItem(STUDENT_KEY)
  if (!id) {
    id = 'student-' + (globalThis.crypto?.randomUUID?.() || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`)
    localStorage.setItem(STUDENT_KEY, id)
  }
  return id
}

export const SELECTION_KEY = 'medlearn-practice-selection'
let accessToken = ''
export function saveSelection(selection: Selection) {
  accessToken = selection.accessToken
  sessionStorage.setItem(SELECTION_KEY, JSON.stringify({ persona: selection.persona, studentId: selection.studentId, mode: selection.mode }))
}
export type Selection = { persona: string; studentId: string; accessToken: string; mode: 'voice' | 'text' }
export function readSelection(): Selection | null {
  try {
    const s = JSON.parse(sessionStorage.getItem(SELECTION_KEY) || 'null') as Selection | null
    return s && PATIENTS.some((p) => p.id === s.persona) && !!s.studentId?.trim() ? { ...s, mode: s.mode === 'text' ? 'text' : 'voice', accessToken } : null
  } catch { return null }
}
