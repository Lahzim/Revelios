export interface Citation { turn_id: number; quote: string }
export interface Turn {
  id: number; idx: number | null; role: string; text: string; transcription_quality?: string;
  source?: string | null; delivery_status?: string | null; association_status?: string | null
}
export interface Card {
  scope: string; observable: string; applicability: string; abstain_when: string;
  anchors: string[]; source_ids: string[]
}
export interface Resource {
  title: string; url: string; version: string; locator: string; summary: string;
  scope_limits: string; rights: string; purpose: string
}
export interface Rating {
  status: string; score: number | null; rationale: string; evidence: Citation[]
}
export interface Feedback { criterion: string; text: string; evidence: Citation[] }
export interface GradeSection {
  id: string; title: string; weight: number; criterion_ids: string[];
  status: string; percentage: number | null; reason: string;
  rated_count: number; applicable_count: number; not_applicable_count: number; contribution: number | null
}
export interface Grading {
  policy_version: string; policy_sha256: string; status: string; percentage: number | null;
  sections: GradeSection[]; criterion_percentages: Record<string, number | null>;
  criterion_defaults?: Record<string, number>;
  criterion_statuses: Record<string, string>;
  not_applicable_counts_as_zero?: boolean;
  unweighted_criteria: string[]; unmapped_criteria: string[]; reason: string; formula: string; formative: boolean
}
export interface Report {
  status: string; mock: boolean; reason_codes: string[]; criteria: Record<string, Rating>;
  strengths: Feedback[]; actions: Feedback[]; case_consistency?: string
  validation_failure?: { stage: string; issues: { path?: string; type: string; message?: string }[] }
  provider_failure?: ProviderFailure
  validation_adjustments?: { kind: string; criterion?: string; index?: number; reason: string }[]
  review?: { verdict: string; reason_codes: string[] }
  grading?: Grading
  excluded_turn_ids?: number[]
  integrity_observations?: { kind: string; reason: string; original_flag: unknown }[]
}
export interface ProviderFailure {
  stage: string; type: string; http_status?: number; timeout_seconds?: number;
  finish_reason?: string; max_tokens?: number; output_tokens?: number | null; inferred_from_recorded_usage?: boolean
}
export interface LabView {
  run_id: string; preview_sha256: string;
  requires_preview?: boolean;
  grading: Grading;
  recovery?: { source_run_id: string; from_stage: string; reused_stages: string[]; model_calls_remaining: number; prepared: boolean } | null;
  prepared: {
    assessment_profile: string;
    turns: Turn[]; model: string; provider: string; mock: boolean; transcript_complete: boolean | null;
    release: { criteria: Record<string, Card>; reference_context: Record<string, Resource>;
      persona_context: Record<string, unknown>; rubric_version: string }
  };
  report: Report | null;
  failure_diagnostics?: ProviderFailure | null;
  trace: { stage: string; messages: { role: string; content: string }[] | null; output: unknown }[]
}
export interface LabConfig {
  provider: string; model: string; mock: boolean; ready: boolean;
  required_key: string; reason: string | null
}

export async function request<T>(path: string, body?: unknown): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), body && path.startsWith('/runs/') && !path.endsWith('/retry-preview') ? 915_000 : 15_000);
  try {
    const response = await fetch(`/api/assessment-lab${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    const raw = await response.text();
    let data;
    try { data = JSON.parse(raw); }
    catch { throw new Error('The backend returned an invalid response. Check that it is running on port 8000.'); }
    if (!response.ok) {
      throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the JSON fields and try again.');
    }
    return data as T;
  } catch (failure) {
    if (failure instanceof Error && failure.name === 'AbortError') {
      throw new Error('The backend request timed out. Check the saved run before starting another assessment.');
    }
    throw failure;
  } finally { clearTimeout(timeout); }
}
