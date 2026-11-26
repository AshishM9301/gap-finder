import type { components } from "./types";

/** Generated OpenAPI schemas. */
export type HealthResponse = components["schemas"]["HealthResponse"];
export type DocumentMetadata = components["schemas"]["DocumentMetadata"];
export type DocumentDeleted = components["schemas"]["DocumentDeleted"];
export type DocumentKind = DocumentMetadata["kind"];
export type SessionCreated = components["schemas"]["SessionCreated"];
export type SessionState = components["schemas"]["SessionState"];
export type SessionHeartbeatResponse = components["schemas"]["SessionHeartbeat"];
export type SessionDeleted = components["schemas"]["SessionDeleted"];
export type StatusResponse = components["schemas"]["StatusResponse"];

export type JsonObject = Record<string, unknown>;

/**
 * The jobs endpoints are contract-first: docs/API.md §1 defines them, but the spec does not serve
 * them until Q2 (T-023). These types match the documented shapes and can be replaced by generated
 * types when the endpoints land.
 */
export type JobStatusValue = "queued" | "running" | "done" | "failed" | "cancelled";

export interface JobRequest {
  document_id: string;
  jd_text?: string;
  jd_document_id?: string;
}

export interface JobAccepted {
  id: string;
  status: "queued";
}

export interface JobStatus {
  id: string;
  status: JobStatusValue;
  step: string;
  progress_pct: number;
  error?: string | null;
  /** The resume this analysis used — "New JD" re-analyses the same document (T-046). */
  document_id?: string | null;
  created_at: string;
  finished_at?: string | null;
}

/** `GET /api/v1/jobs` — the session's analyses, newest first. */
export interface JobSummary {
  id: string;
  status: string;
  step: string;
  progress_pct: number;
  score?: number | null;
  band?: string | null;
  /** A failed analysis keeps its fixed, user-safe sentence, so the list can show why (T-046). */
  error?: string | null;
  created_at: string;
}

/** `/ops` — the ai service's aggregate over the ledger, relayed by the api. */
export interface OpsLatency {
  mean_ms: number;
  p50_ms: number;
  p95_ms: number;
}

export interface OpsJobRef {
  job_id: string;
  calls: number;
  failures: number;
  last_at: string | null;
}

export interface OpsModelRow {
  model: string;
  provider: string;
  role: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  failures: number;
  latency: OpsLatency;
  cost_usd: number;
  jobs: OpsJobRef[];
}

export interface OpsStepRow {
  step: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  failures: number;
  latency: OpsLatency;
  cost_usd: number;
}

/**
 * The deterministic scan's own counters (T-070). Counts and ratios only — the ai service never
 * sends a term, a span or a sentence. The rates are `null` when the denominator is zero, so the
 * page can say "not measured yet" instead of inventing 0 %.
 */
export interface OpsScan {
  scans: number;
  requirements: number;
  catalogue_hits: number;
  matched: number;
  ambiguous: number;
  tokens: number;
  unmatched_tokens: number;
  catalogue_hit_rate: number | null;
  ambiguity_rate: number | null;
  unmatched_token_rate: number | null;
}

export interface OpsUsage {
  since: string;
  until: string;
  model: string | null;
  cost_known: boolean;
  totals: {
    calls: number;
    input_tokens: number;
    output_tokens: number;
    failures: number;
    cost_usd: number;
  };
  by_model: OpsModelRow[];
  by_step: OpsStepRow[];
  /** The scan block arrived with T-070; an ai service from before it does not send one. */
  scan?: OpsScan;
}

/** The ai service's per-job run view, relayed by the api (numbers and pointers only). */
export interface OpsJobView {
  job: {
    id: string;
    status: string;
    step: string;
    progress_pct: number;
    error: string | null;
  };
  analysis: {
    id: string;
    score: number;
    band: string;
    created_at: string;
  } | null;
  tasks: Array<{
    id: string;
    seq: number;
    title: string;
    status: string;
    role: string;
    attempt: number;
  }>;
  reports: Array<{ task_id: string; status: string; claim_count: number }>;
  verifications: Array<{ task_id: string; decision: string; rationale: string }>;
  decisions: Array<{ decision: string; rationale: string }>;
  artifacts: Array<{ kind: string; path: string; sha256: string }>;
  llm_calls: Array<{
    step: string;
    role: string;
    model: string;
    input_tokens: number;
    output_tokens: number;
    cost_usd: number;
    latency_ms: number;
    ok: boolean;
  }>;
}

/** The report payload, exactly the 16 keys of `docs/API.md` §4. */
export type Band = "strong" | "moderate" | "weak";

export interface ReportFactors {
  required_coverage: number;
  nice_to_have: number;
  experience_fit: number;
  cert_gate: number;
  experience_delta: number;
  seniority_delta: number;
  /** T-080: the +1 is a worst-case default when no title was read — not a claim about the person. */
  seniority_unread?: boolean;
}

export interface ReportCourse {
  name: string;
  provider: string;
  url: string;
  hours: number;
  price_usd: number;
  free: boolean;
}

export interface ReportGapCert {
  name: string;
  issuer: string | null;
  required: boolean;
  url: string;
}

export interface ReportMatched {
  skill: string;
  requirement?: string;
  jd_evidence: string;
  doc_evidence: string | null;
}

export interface ReportMissing {
  skill: string;
  requirement?: string;
  importance: number;
  required: boolean;
  jd_evidence: string;
  doc_evidence: string | null;
  courses: ReportCourse[];
  certs: ReportGapCert[];
}

export type ReportExcess = {
  skill: string;
};

/** Free text the catalogue could not name — a question, never a gap and never an "extra" (T-048). */
export interface ReportUnmapped {
  side: "profile" | "requirement";
  text: string;
  evidence: string;
}

export interface ReportCertification {
  name: string;
  issuer: string | null;
  required: boolean;
  held: boolean;
  evidence: string;
  held_evidence?: string | null;
}

export interface ReportPlanStep {
  step: number;
  skill: string;
  prereqs: string[];
  est_hours: number;
  free: boolean;
}

/**
 * A matched skill is not always a proven one (T-066). Only spans a rule could not read carry one of
 * these; `doc_evidence` is the document's own span, so the reader can check the verdict themselves.
 */
export interface ReportJudgement {
  skill: string;
  strength: "evidenced" | "mentioned" | "negated";
  trigger: string;
  doc_evidence: string;
}

export interface JobReport {
  job_id: string;
  score: number;
  band: Band;
  factors: ReportFactors;
  matched: ReportMatched[];
  missing: ReportMissing[];
  excess: ReportExcess[];
  /** The items our catalogue could not name; `side` says whose text it is (T-048). */
  unmapped?: ReportUnmapped[];
  certs_required: ReportCertification[];
  certs_missing: string[];
  learning_plan: ReportPlanStep[];
  tips: string[];
  fit_summary: string;
  /** T-080: the page and the Markdown quote this same sentence; null when the title was read. */
  seniority_note?: string | null;
  /** The claims a chain could not evidence, so they are not in the report (T-047/T-050). */
  warnings?: string[];
  /** Verdicts on the spans a rule could not read; an ordinary match has none (T-066). */
  judgements?: ReportJudgement[];
  /** How many skills the catalogue holds, so the page never hard-codes it (T-048). */
  catalogue_rows?: number;
  low_confidence: boolean;
  failed_checks: string[];
  models: Record<string, string>;
  created_at: string;
}

export interface JobEvent {
  job_id: string;
  seq: number;
  step: string;
  status: "started" | "ok" | "failed" | "info";
  message: string;
  payload?: JsonObject;
}

/** `navigator.sendBeacon` target: POST, no body, no content type. */
export const SESSION_END_PATH = "/api/v1/session/end";

export interface RequestOptions {
  /** Absolute URL, or "" for same-origin (the Next rewrite proxy). Defaults to resolution below. */
  baseUrl?: string;
  signal?: AbortSignal;
  /** Injectable for tests; defaults to the global fetch. */
  fetchImpl?: typeof fetch;
  method?: string;
  body?: BodyInit | null;
  headers?: Record<string, string>;
  credentials?: RequestCredentials;
}

export interface ResolveBaseUrlOptions {
  /** Override the runtime detection (tests). */
  server?: boolean;
  /** Server-side API address. Defaults to API_INTERNAL_URL, then the compose hostname. */
  internalUrl?: string;
}

/**
 * The only place a base URL is decided.
 *
 * - server (RSC / route work): the trusted `API_INTERNAL_URL`.
 * - browser: "" — a same-origin relative URL, proxied by Next to the API (`next.config.ts`).
 *   This keeps the API origin out of the bundle and avoids CORS.
 */
export function resolveBaseUrl(options: ResolveBaseUrlOptions = {}): string {
  const onServer = options.server ?? typeof window === "undefined";
  if (!onServer) {
    return "";
  }
  const internalUrl = options.internalUrl ?? process.env.API_INTERNAL_URL ?? "http://api:8000";
  return internalUrl.replace(/\/+$/, "");
}

/** Mirrors the API's error envelope: {"error":{"code","message"}}. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | undefined;

  constructor(status: number, code: string, message: string, requestId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  const requestId = response.headers.get("x-request-id") ?? undefined;

  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  const envelope = body as { error?: { code?: unknown; message?: unknown } } | null;
  const code = typeof envelope?.error?.code === "string" ? envelope.error.code : "http_error";
  const message =
    typeof envelope?.error?.message === "string"
      ? envelope.error.message
      : `Request failed with status ${response.status}.`;

  return new ApiError(response.status, code, message, requestId);
}

/**
 * Uploads go **directly** to the API origin, not through the Next rewrite. The Next proxy
 * stalls a multipart body over ~10 MB, which hid the API's own 413. Everything else stays
 * same-origin; cookies are host-scoped, so the session set by the upload is visible to both
 * origins. CORS is enabled for ALLOWED_ORIGINS with credentials.
 */
export function resolveBrowserApiUrl(options: ResolveBaseUrlOptions = {}): string {
  const value = options.internalUrl ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return value.replace(/\/+$/, "");
}

/** The only fetch call site in the app. */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const doFetch = options.fetchImpl ?? fetch;
  const baseUrl = options.baseUrl ?? resolveBaseUrl();

  const response = await doFetch(`${baseUrl}${path}`, {
    method: options.method ?? "GET",
    headers: { accept: "application/json", ...options.headers },
    body: options.body,
    signal: options.signal,
    credentials: options.credentials,
  });

  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as T;
}

/** A binary response (the report download); errors still use the JSON envelope. */
async function requestBlob(path: string, options: RequestOptions = {}): Promise<Blob> {
  const doFetch = options.fetchImpl ?? fetch;
  const baseUrl = options.baseUrl ?? resolveBaseUrl();

  const response = await doFetch(`${baseUrl}${path}`, {
    method: options.method ?? "GET",
    headers: { accept: "*/*", ...options.headers },
    signal: options.signal,
    credentials: options.credentials,
  });

  if (!response.ok) {
    throw await toApiError(response);
  }
  return response.blob();
}

export function health(options: RequestOptions = {}): Promise<HealthResponse> {
  return request<HealthResponse>("/api/v1/health", options);
}

export function getStatus(options: RequestOptions = {}): Promise<StatusResponse> {
  return request<StatusResponse>("/api/v1/status", options);
}

export function createSession(options: RequestOptions = {}): Promise<SessionCreated> {
  return request<SessionCreated>("/api/v1/session", { ...options, method: "POST" });
}

export function getSession(options: RequestOptions = {}): Promise<SessionState> {
  return request<SessionState>("/api/v1/session", options);
}

export function extendSession(options: RequestOptions = {}): Promise<SessionState> {
  return request<SessionState>("/api/v1/session/extend", { ...options, method: "POST" });
}

/** The liveness ping: slides the idle deadline only (no document count, no audit row). */
export function heartbeatSession(
  options: RequestOptions = {},
): Promise<SessionHeartbeatResponse> {
  return request<SessionHeartbeatResponse>("/api/v1/session/heartbeat", {
    ...options,
    method: "POST",
  });
}

export function endSession(options: RequestOptions = {}): Promise<SessionDeleted> {
  return request<SessionDeleted>("/api/v1/session", { ...options, method: "DELETE" });
}

export function getDocument(
  documentId: string,
  options: RequestOptions = {},
): Promise<DocumentMetadata> {
  return request<DocumentMetadata>(`/api/v1/documents/${encodeURIComponent(documentId)}`, options);
}

export function deleteDocument(
  documentId: string,
  options: RequestOptions = {},
): Promise<DocumentDeleted> {
  return request<DocumentDeleted>(`/api/v1/documents/${encodeURIComponent(documentId)}`, {
    ...options,
    method: "DELETE",
  });
}

/** Multipart upload. No manual content-type: the browser sets the boundary. */
export function uploadDocument(
  file: File,
  kind: DocumentKind,
  options: RequestOptions = {},
): Promise<DocumentMetadata> {
  const form = new FormData();
  form.append("file", file);
  form.append("kind", kind);

  const onServer = typeof window === "undefined";
  return request<DocumentMetadata>("/api/v1/documents", {
    ...options,
    baseUrl:
      options.baseUrl ?? (onServer ? resolveBaseUrl() : resolveBrowserApiUrl()),
    credentials: options.credentials ?? "include",
    method: "POST",
    body: form,
  });
}

/**
 * The jobs endpoint lands with Q2. The UI does not call this yet (Analyse stays disabled);
 * the method exists so the call shape is typed and tested ahead of time.
 */
export function createJob(
  payload: JobRequest,
  options: RequestOptions = {},
): Promise<JobAccepted> {
  return request<JobAccepted>("/api/v1/jobs", {
    ...options,
    method: "POST",
    headers: { "content-type": "application/json", ...options.headers },
    body: JSON.stringify(payload),
  });
}

export function getJob(jobId: string, options: RequestOptions = {}): Promise<JobStatus> {
  return request<JobStatus>(`/api/v1/jobs/${encodeURIComponent(jobId)}`, options);
}

/** The session's analyses, newest first. */
export function listJobs(options: RequestOptions = {}): Promise<JobSummary[]> {
  return request<JobSummary[]>("/api/v1/jobs", options);
}

/** The operator's aggregate over the ledger (relayed from the ai service). */
export function opsUsage(since: string, options: RequestOptions = {}): Promise<OpsUsage> {
  return request<OpsUsage>(
    `/api/v1/ops/usage?since=${encodeURIComponent(since)}`,
    options,
  );
}

/** One job's run view for the drill-down. */
export function opsJob(jobId: string, options: RequestOptions = {}): Promise<OpsJobView> {
  return request<OpsJobView>(`/api/v1/ops/jobs/${encodeURIComponent(jobId)}`, options);
}

export function getJobResult(jobId: string, options: RequestOptions = {}): Promise<JobReport> {
  return request<JobReport>(`/api/v1/jobs/${encodeURIComponent(jobId)}/result`, options);
}

/** The same-origin download path; the response carries the file name and content type. */
export function downloadPath(jobId: string, format: "md" | "json" = "md"): string {
  return `/api/v1/jobs/${encodeURIComponent(jobId)}/download?format=${format}`;
}

export function cancelJob(jobId: string, options: RequestOptions = {}): Promise<JobStatus> {
  return request<JobStatus>(`/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`, {
    ...options,
    method: "POST",
  });
}

export function downloadJob(
  jobId: string,
  format: "md" | "json" = "md",
  options: RequestOptions = {},
): Promise<Blob> {
  return requestBlob(downloadPath(jobId, format), options);
}

/**
 * SSE wrapper for `GET /jobs/{id}/events`. `EventSource` is not `fetch`, but it lives here so the
 * whole API surface stays in one file.
 *
 * **It goes to the API origin directly**, like uploads (`AD-013`): the Next rewrite buffers a
 * streaming response and delivers every frame when the stream closes, so the live progress would
 * arrive only at the end. Cross-origin `EventSource` sends the session cookie with
 * `withCredentials`, and the API's CORS allows the web origin.
 */
export function openJobEvents(
  jobId: string,
  handlers: { onEvent?: (event: JobEvent) => void } = {},
  options: { baseUrl?: string } = {},
): EventSource {
  const baseUrl = options.baseUrl ?? resolveBrowserApiUrl();
  const source = new EventSource(
    `${baseUrl}/api/v1/jobs/${encodeURIComponent(jobId)}/events`,
    { withCredentials: true },
  );

  const dispatch = (message: MessageEvent<string>) => {
    handlers.onEvent?.(JSON.parse(message.data) as JobEvent);
  };
  for (const name of ["progress", "done", "error"] as const) {
    source.addEventListener(name, dispatch as EventListener);
  }
  return source;
}
