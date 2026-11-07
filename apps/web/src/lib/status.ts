import type { StatusResponse } from "./api/client";

export type ServiceState = "ok" | "down" | "unknown";

export interface StatusView {
  api: ServiceState;
  db: ServiceState;
  redis: ServiceState;
  ai: ServiceState;
  /** False when the dashboard could not reach the API at all. */
  reachable: boolean;
  checkedAt: string | null;
}

/**
 * What to show when the status request itself fails. The api is the thing that could not be
 * reached; the dependencies are unknown because nobody could ask. Never throws.
 */
export function unreachableStatus(checkedAt: string | null = null): StatusView {
  return {
    api: "down",
    db: "unknown",
    redis: "unknown",
    ai: "unknown",
    reachable: false,
    checkedAt,
  };
}

export function toStatusView(status: StatusResponse, checkedAt = new Date().toISOString()): StatusView {
  return {
    api: status.api,
    db: status.db,
    redis: status.redis,
    ai: status.ai,
    reachable: true,
    checkedAt,
  };
}

/**
 * Loads the status with a fallback: a rejected fetch is a state, not a crash. The page must render
 * when the API is down — that is the moment someone opens it.
 */
export async function loadStatus(
  fetchStatus: () => Promise<StatusResponse>,
  checkedAt = new Date().toISOString(),
): Promise<StatusView> {
  try {
    return toStatusView(await fetchStatus(), checkedAt);
  } catch {
    return unreachableStatus(checkedAt);
  }
}
