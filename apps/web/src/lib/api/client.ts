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
  created_at: string;
  finished_at?: string | null;
}

export type JobReport = JsonObject;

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

export function getJobResult(jobId: string, options: RequestOptions = {}): Promise<JobReport> {
  return request<JobReport>(`/api/v1/jobs/${encodeURIComponent(jobId)}/result`, options);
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
  return requestBlob(
    `/api/v1/jobs/${encodeURIComponent(jobId)}/download?format=${format}`,
    options,
  );
}

/**
 * SSE wrapper for `GET /jobs/{id}/events`. `EventSource` is not `fetch`, but it lives here so the
 * whole API surface stays in one file. Same-origin, so the session cookie rides along.
 */
export function openJobEvents(
  jobId: string,
  handlers: { onEvent?: (event: JobEvent) => void } = {},
): EventSource {
  const source = new EventSource(`/api/v1/jobs/${encodeURIComponent(jobId)}/events`);

  const dispatch = (message: MessageEvent<string>) => {
    handlers.onEvent?.(JSON.parse(message.data) as JobEvent);
  };
  for (const name of ["progress", "done", "error"] as const) {
    source.addEventListener(name, dispatch as EventListener);
  }
  return source;
}
