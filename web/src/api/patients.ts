import type { PublishedPatient } from './classroom'
import type { PatientFile } from '../types'

export const PATIENTS: PatientFile[] = [
  { id: 'patient_01', no: 'Patient 01', name: 'David Miller', sub: '60 years', age: 60, photo: '/patients/face-david.png', locked: false, fields: [] },
  { id: 'patient_02', no: 'Patient 02', name: 'Sarah Carter', sub: '40 years', age: 40, photo: '/patients/face-sarah.png', locked: false, fields: [] },
  { id: 'patient_03', no: 'Patient 03', name: 'Michael Bennett', sub: '26 years', age: 26, photo: '/patients/face-michael.png', locked: false, fields: [] },
  { id: 'patient_04', no: 'Patient 04', name: 'Robert Hayes', sub: '17 years', age: 17, photo: '/patients/face-robert.png', locked: false, fields: [] },
].map((p) => ({
  ...p,
  fields: [
    { k: 'Name', v: p.name },
    { k: 'Age', v: String(p.age) },
    // The case's opening complaint, the only fact not gated behind a question (cases/chest_tightness.json).
    { k: 'Reason for visit', v: '“My chest has felt tight.”' },
    { k: 'Past appointments', v: 'Not recorded', placeholder: true },
  ],
}))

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
export const studentToken = () => accessToken
export function saveSelection(selection: Selection) {
  accessToken = selection.accessToken
  sessionStorage.setItem(SELECTION_KEY, JSON.stringify({ persona: selection.persona, studentId: selection.studentId, mode: selection.mode, patient: selection.patient }))
}
export type Selection = { persona: string; studentId: string; accessToken: string; mode: 'voice' | 'text'; patient?: PublishedPatient }
export function readSelection(): Selection | null {
  try {
    const s = JSON.parse(sessionStorage.getItem(SELECTION_KEY) || 'null') as Selection | null
    return s && selectedPatient(s) && !!s.studentId?.trim() ? { ...s, mode: s.mode === 'text' ? 'text' : 'voice', accessToken } : null
  } catch { return null }
}

export function classFile(p: PublishedPatient): PatientFile {
  return { id: p.id, name: p.name, age: p.age, presentation: p.presentation, no: 'Class patient',
    sub: p.age + ' years', locked: false, fields: [{ k: 'Name', v: p.name }, { k: 'Age', v: String(p.age) }] }
}

export function selectedPatient(s: Selection | null) {
  const builtIn = PATIENTS.find((p) => p.id === s?.persona)
  if (builtIn) return builtIn
  if (s?.patient && s.patient.id === s.persona && /^custom_[a-f0-9]{32}$/.test(s.persona)) return classFile(s.patient)
}
