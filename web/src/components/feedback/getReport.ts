import { REPORT } from '../../mock/report'
import type { MockReport } from '../../types'

// shortcut: no session state in the app yet, so screens pass this fixed id. Replace when sessions exist.
export const DEMO_SESSION_ID = 'demo'

// The one data entry point for Finish and Feedback. shortcut: returns the mock for every id;
// swap for the grader's POST /sessions/{id}/end report (async) when P3's shape is final.
export function getReport(_sessionId: string): MockReport {
  return REPORT
}
