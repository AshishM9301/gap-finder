import type { components } from "./types";

/** The generated OpenAPI schema for `GET /api/v1/health`. */
export type HealthResponse = components["schemas"]["HealthResponse"];

export interface RequestOptions {
  /** Absolute URL, or "" for same-origin (the Next rewrite proxy). Defaults to resolution below. */
  baseUrl?: string;
  signal?: AbortSignal;
  /** Injectable for tests; defaults to the global fetch. */
  fetchImpl?: typeof fetch;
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

/** The only fetch call site in the app. */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const doFetch = options.fetchImpl ?? fetch;
  const baseUrl = options.baseUrl ?? resolveBaseUrl();

  const response = await doFetch(`${baseUrl}${path}`, {
    headers: { accept: "application/json" },
    signal: options.signal,
  });

  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as T;
}

export function health(options: RequestOptions = {}): Promise<HealthResponse> {
  return request<HealthResponse>("/api/v1/health", options);
}
