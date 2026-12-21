export type Variant = "baseline" | "grounded";
export type ReviewInput = {
  usefulness: "useful" | "needs_edit" | "unsupported";
  claim_support: "supported" | "unsupported" | "uncertain";
  concise: boolean;
  note: string;
  review_seconds: number | null;
};
export type Review = ReviewInput & {
  run_id: string;
  case_id: string;
  updated_at: string;
  revision: number;
  timing_method: string;
};
export type RunCard = {
  run_id: string;
  started_at: string;
  provider: string;
  deployment: string;
  dataset_version: string;
  dataset_sha256: string;
  prompt_version: string;
  variant: Variant;
  source: "recorded" | "live";
  status: string;
  total_cases: number;
  attempted_count: number;
  automatic_pass_count: number;
  request_or_schema_failures: number;
  review_count: number;
  input_tokens: number | null;
  output_tokens: number | null;
  estimated_cost_usd: number | null;
  price_profile: string | null;
  estimate_note: string | null;
  job_id: string | null;
};
export type Expected = {
  missing_documents: string[];
  flags: string[];
  eligibility: string;
  next_step: string;
};
export type CaseOutput = Expected & {
  summary: string;
  evidence: { source_id: string; quote: string }[];
  human_review_required: boolean;
  coverage_determination: string;
  clinical_decision: string;
  message_action: string;
};
export type CaseResult = {
  case_id: string;
  prompt: string;
  prompt_sha256: string;
  output: CaseOutput | null;
  error: { code: string; detail: string } | null;
  latency_seconds: number;
  usage: {
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    model: string;
  } | null;
  checks: Record<string, boolean>;
  estimated_cost_usd: number | null;
};
export type CaseInput = {
  synthetic: true;
  patient_id: string;
  patient: {
    state: string;
    record_patient_id: string | null;
    name: string | null;
  };
  documents: {
    state: string;
    records: {
      source_id: string;
      patient_id: string;
      kind: string;
      request_reference: string;
      content: string;
    }[];
  };
  eligibility: {
    state: string;
    record_patient_id: string | null;
    value: string | null;
  };
};
export type Example = {
  case_id: string;
  scenario: string;
  input: CaseInput;
  expected: Expected;
};
export type SnapshotCase = Pick<Example, "case_id" | "scenario" | "expected">;
export type DatasetDetail = {
  dataset: { version: string; description: string; examples: Example[] };
  sha256: string;
};
export type CaseDetail = Example & {
  run_id: string;
  evidence_sources: Record<string, string>;
  result: CaseResult | null;
  review: Review | null;
};
export type RunDetail = {
  run: RunCard;
  dataset_match: boolean;
  reviews: Review[];
  snapshot_cases: SnapshotCase[];
  report: { results: CaseResult[]; limitations: string[] };
};
export type Job = {
  job_id: string;
  run_id: string;
  request_id: string;
  state: string;
  variant: Variant;
  total_cases: number;
  completed_cases: number;
  started_cases: number;
  current_case_id: string | null;
  max_output_tokens: number;
  planning_estimate_usd: number;
  estimate_note: string;
  created_at: string;
  updated_at: string;
  error: string | null;
};
export type Configuration = {
  dataset: { version: string; sha256: string; case_count: number };
  datasets: { version: string; sha256: string; case_count: number }[];
  prompts: { variant: Variant; version: string; label: string }[];
  provider: {
    provider: string;
    deployment: string;
    ready_to_attempt: boolean;
    detail: string;
  };
  limits: {
    max_cases: number;
    max_output_tokens: number;
    max_active_jobs: number;
  };
  pricing: {
    currency: string;
    per_case_planning_estimate_usd: number;
    profile: string;
    input_usd_per_million: number;
    output_usd_per_million: number;
    verified_at: string;
    source_url: string;
    estimate_note: string;
  };
  active_job: Job | null;
  limitations: string[];
};

export async function evaluationRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`/api/evaluations${path}`, {
    ...options,
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const data = await response.json().catch(() => null);
  if (!response.ok)
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : "The evaluation service could not complete this request.",
    );
  return data as T;
}
export const titleCase = (value: string) =>
  value.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
export const money = (value: number | null | undefined) =>
  value == null
    ? "Unpriced"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        minimumFractionDigits: 3,
        maximumFractionDigits: 4,
      }).format(value);
export const dateLabel = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
export function medianLatency(results: CaseResult[]) {
  const values = results.map((r) => r.latency_seconds).sort((a, b) => a - b);
  const middle = Math.floor(values.length / 2);
  return values.length
    ? (values.length % 2
        ? values[middle]
        : (values[middle - 1] + values[middle]) / 2
      ).toFixed(1)
    : "—";
}
export const activeJob = (job: Job | null) =>
  !!job && ["queued", "running"].includes(job.state);
