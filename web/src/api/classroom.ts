import { localStudentId, studentToken } from './patients'

export type PublishedPatient = {
  id: string
  name: string
  age: number
  presentation: 'female' | 'male'
}
export type TeacherPatient = PublishedPatient & { personality: string; symptoms: string }
export type Enrollment = { teacher: string; display_name: string }
export type Classroom = { enrollment: Enrollment | null; patients: PublishedPatient[] }
export type Workspace = {
  name: string
  class_code: string
  patients: TeacherPatient[]
  students: { id: string; demo?: boolean; display_name: string; sessions: number; completed: number; last_practice: string | null }[]
}

async function request<T>(path: string, headers: Record<string, string>, method = 'GET', body?: object): Promise<T> {
  const response = await fetch('/api' + path, {
    method, cache: 'no-store', signal: AbortSignal.timeout(12000),
    headers: body ? { ...headers, 'Content-Type': 'application/json' } : headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Request failed (HTTP ' + response.status + ').')
  }
  return response.json()
}

export const workspace = () => request<Workspace>('/teacher/workspace', {})
export const publishPatient = (patient: Omit<TeacherPatient, 'id'>) =>
  request<{ id: string }>('/teacher/patients', {}, 'POST', patient)

export function getClass(id = localStudentId(), token = studentToken()) {
  return request<Classroom>('/students/' + encodeURIComponent(id) + '/class', { 'X-Medlearn-Token': token })
}
export function changeClass(method: 'PUT' | 'DELETE', body?: { class_code: string; display_name: string }) {
  return request<{ enrollment: Enrollment | null }>('/students/' + encodeURIComponent(localStudentId()) + '/class',
    { 'X-Medlearn-Token': studentToken() }, method, body)
}

export type StudentProgress = {
  id: string; display_name: string; joined_at: string; demo?: boolean
  sessions: {
    id: string; patient_name: string | null; patient_age: number | null; started_at: string; ended_at: string | null
    assessment_status: string | null; grading_status: string | null; percentage: number | null
    strengths: { text: string }[]; actions: { text: string }[]
    criteria: { id: string; score: number | null; status: string; rationale: string | null }[]
  }[]
}
export const studentProgress = (id: string) =>
  request<StudentProgress>('/teacher/students/' + encodeURIComponent(id) + '/progress', {})
