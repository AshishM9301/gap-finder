import type { components } from "./types";

/** Generated OpenAPI schemas. */
export type HealthResponse = components["schemas"]["HealthResponse"];
export type DocumentMetadata = components["schemas"]["DocumentMetadata"];
export type DocumentKind = DocumentMetadata["kind"];
export type SessionState = components["schemas"]["SessionState"];
export type SessionDeleted = components["schemas"]["SessionDeleted"];

export interface JobRequest {
  document_id: string;
  jd_text?: string;
  jd_document_id?: string;
}

export interface JobAccepted {
  id: string;
  status: string;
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

export function health(options: RequestOptions = {}): Promise<HealthResponse> {
  return request<HealthResponse>("/api/v1/health", options);
}

export function getSession(options: RequestOptions = {}): Promise<SessionState> {
  return request<SessionState>("/api/v1/session", options);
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

export function endSession(options: RequestOptions = {}): Promise<SessionDeleted> {
  return request<SessionDeleted>("/api/v1/session", { ...options, method: "DELETE" });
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
