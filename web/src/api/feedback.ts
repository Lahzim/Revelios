import type { Card, Citation, Feedback, Grading, Report, Resource, Turn } from './assessment'

export interface AssessmentSubmission {
  diagnosis: string
  reflection: Record<string, string>
  transcript_complete: boolean | null
}

interface TranscriptMessage {
  role?: string
  speaker?: string
  text: string
  source?: string | null
  delivery_status?: string | null
  association_status?: string | null
}

export function isFinalTranscriptText(turn: TranscriptMessage): boolean {
  const speaker = turn.speaker || turn.role
  return (speaker === 'student' || speaker === 'patient') && typeof turn.text === 'string' && !!turn.text.trim()
    && (turn.source === 'voice' || turn.source === 'typed') && turn.association_status === 'matched'
    && (turn.delivery_status === 'final' || (speaker === 'patient' && turn.delivery_status === 'generated_unverified'))
}

export interface FeedbackCriterion {
  id: string
  status: string
  score: number | null
  rationale: string
  evidence: Citation[]
  strengths: Feedback[]
  actions: Feedback[]
}

export interface ComfortHistory {
  start: number
  end: number
  patient_left: boolean
  changes: { turn_id: number; before: number; after: number; reaction: string }[]
  unrated_turns: number
}

export type PracticeSection = 'communication' | 'history' | 'closure'
export type PracticeStatus = 'available' | 'provisional' | 'unavailable' | 'processing' | 'demo' | 'partial' | 'not_applicable'

export interface PracticeScore {
  percentage: number | null
  status: PracticeStatus
}

export interface PracticeAttempt extends PracticeScore {
  session_id: string
  patient_name: string | null
  mode?: 'voice' | 'text'
  finished_at: string
  has_feedback: boolean
  sections: (PracticeScore & { id: PracticeSection })[]
  comfort: Pick<ComfortHistory, 'start' | 'end' | 'patient_left'> | null
}

export interface PracticeProgress {
  total: number
  attempts: PracticeAttempt[]
}

export interface FeedbackView {
  session_id: string
  patient: { name: string | null; age: number | null }
  status: string
  processing?: ProcessingStatus
  mock: boolean
  reason_codes: string[]
  transcript: Turn[]
  transcript_complete: boolean | null
  transcript_policy?: 'verified' | 'as_recorded'
  criteria: FeedbackCriterion[]
  rubric: Record<string, Card>
  sources: Record<string, Resource>
  grading: Grading
  comfort?: ComfortHistory | null
  diagnosis_given: string
  reflection: Record<string, string>
  case_consistency?: string
  excluded_turn_ids: number[]
  integrity_observations: { kind: string; reason: string }[]
  assessment_context: { profile: string | null; case_context_included: boolean; persona_context_included: boolean }
}

export interface ProcessingStatus {
  state: 'not_started' | 'running' | 'completed' | 'stopped'
  terminal: boolean
  stage: string | null
  completed_stages: string[]
  title: string
  message: string
  reason_codes: string[]
}

export class FeedbackRequestError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export function loadAssessmentStatus(sessionId: string, token: string): Promise<ProcessingStatus> {
  return api(`/sessions/${encodeURIComponent(sessionId)}/assessment-status`, token)
}

export async function loadPracticeProgress(studentId: string, token: string): Promise<PracticeProgress> {
  const studentPath = `/students/${encodeURIComponent(studentId)}`
  let view: PracticeProgress
  try {
    view = await api<PracticeProgress>(`${studentPath}/practice-progress`, token)
  } catch (error) {
    if (error instanceof FeedbackRequestError && error.status === 404) return loadProgressFromSavedFeedback(studentPath, token)
    throw error
  }
  if (!Number.isInteger(view.total) || !Array.isArray(view.attempts)) {
    throw Error('The saved practice history could not be read.')
  }
  return view
}

function scoreStatus(status: string): PracticeStatus {
  switch (status) {
    case 'available': case 'provisional': case 'partial': case 'not_applicable': return status
    default: return 'unavailable'
  }
}

async function loadProgressFromSavedFeedback(studentPath: string, token: string): Promise<PracticeProgress> {
  const { sessions } = await api<{ sessions: { id: string; patient_name: string | null; ended_at: string | null }[] }>(`${studentPath}/sessions`, token)
  const completed = sessions.flatMap(({ id, patient_name, ended_at }) => ended_at
    ? [{ session_id: id, patient_name, finished_at: ended_at.replace(' ', 'T') + (ended_at.includes('T') ? '' : 'Z') }] : [])
    .sort((a, b) => b.finished_at.localeCompare(a.finished_at))
  const recent = completed.slice(0, 50)
  const attempts: PracticeAttempt[] = []
  for (let index = 0; index < recent.length; index += 6) {
    attempts.push(...await Promise.all(recent.slice(index, index + 6).map(async session => {
      try {
        const feedback = await loadFeedback(session.session_id, token)
        const comfort = feedback.comfort
        return {
          ...session, has_feedback: true, status: feedback.mock ? 'demo' : scoreStatus(feedback.grading.status),
          percentage: feedback.mock ? null : feedback.grading.percentage,
          sections: feedback.grading.sections.flatMap(({ id, status, percentage }) => id === 'communication' || id === 'history' || id === 'closure'
            ? [{ id, status: scoreStatus(status), percentage }] : []),
          comfort: comfort ? { start: comfort.start, end: comfort.end, patient_left: comfort.patient_left } : null,
        } satisfies PracticeAttempt
      } catch (error) {
        if (!(error instanceof FeedbackRequestError) || (error.status !== 409 && error.status !== 404)) throw error
        const processing = error.status === 409 && (await loadAssessmentStatus(session.session_id, token)).state === 'running'
        return { ...session, has_feedback: processing, status: processing ? 'processing' : 'unavailable', percentage: null, sections: [], comfort: null } satisfies PracticeAttempt
      }
    })))
  }
  return { total: completed.length, attempts }
}

async function api<T>(path: string, token: string, body?: Partial<AssessmentSubmission>): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body ? 'POST' : 'GET',
    headers: { 'X-Medlearn-Token': token, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(body ? 915_000 : 15_000),
  })
  let data
  try { data = await response.json() }
  catch { throw Error('The assessment service returned an unreadable response. Please retry.') }
  if (!response.ok) throw new FeedbackRequestError(response.status, typeof data.detail === 'string' ? data.detail : `Request failed (HTTP ${response.status})`)
  return data as T
}

export function submitAssessment(sessionId: string, body: AssessmentSubmission, token: string): Promise<Report> {
  return api(`/sessions/${encodeURIComponent(sessionId)}/end`, token, body)
}

export function retryRejectedAssessment(sessionId: string, token: string): Promise<Report> {
  return api(`/sessions/${encodeURIComponent(sessionId)}/end?retry_provider_failure=true`, token, {})
}

export async function transcriptCompleteness(sessionId: string, declared: boolean | null, token: string): Promise<boolean> {
  if (declared === false) return false
  const conversation = await api<{ session: { id: string }; messages: TranscriptMessage[] }>(
    `/sessions/${encodeURIComponent(sessionId)}/conversation`, token,
  )
  if (conversation.session?.id !== sessionId || !Array.isArray(conversation.messages)) {
    throw Error('The saved conversation could not be verified. Please retry.')
  }
  return conversation.messages.some(turn => turn.speaker === 'student')
    && conversation.messages.some(turn => turn.speaker === 'patient')
    && conversation.messages.every(isFinalTranscriptText)
}

export async function loadFeedback(sessionId: string, token: string): Promise<FeedbackView> {
  const view = await api<FeedbackView>(`/sessions/${encodeURIComponent(sessionId)}/debrief`, token)
  if (view.session_id !== sessionId || !Array.isArray(view.transcript) || !Array.isArray(view.criteria) || !view.grading?.sections
      || !view.patient || !view.rubric || !view.sources || !view.assessment_context) {
    throw Error('The saved assessment could not be read. Please reload feedback.')
  }
  return view
}

export function assessmentReport(view: FeedbackView): Report {
  return {
    status: view.status, mock: view.mock, reason_codes: view.reason_codes,
    criteria: Object.fromEntries(view.criteria.map(card => [card.id, {
      status: card.status, score: card.score, rationale: card.rationale, evidence: card.evidence,
    }])),
    strengths: view.criteria.flatMap(card => card.strengths),
    actions: view.criteria.flatMap(card => card.actions),
    grading: view.grading, case_consistency: view.case_consistency,
    excluded_turn_ids: view.excluded_turn_ids,
  }
}
