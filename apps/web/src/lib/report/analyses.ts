import type { JobSummary } from "@/lib/api/client";
import { bandLabel } from "./view.ts";

/**
 * The report page's analyses list, as a pure view model.
 *
 * The list is the **session's history**, not an archive: the API returns the session's jobs newest
 * first and this keeps that order (never re-sorts — the order is the payload's). Each row says what
 * the job is worth opening for: the score and band when there is a report, the progress while it
 * runs, and the fixed sentence when it failed (`T-046`).
 */

export type AnalysisState = "running" | "done" | "failed" | "cancelled";

const FAILED_FALLBACK = "The analysis failed.";

export function analysisState(status: string): AnalysisState {
  if (status === "done" || status === "failed" || status === "cancelled") {
    return status;
  }
  return "running";
}

export function stateWord(state: AnalysisState): string {
  if (state === "done") return "done";
  if (state === "failed") return "failed";
  if (state === "cancelled") return "cancelled";
  return "in progress";
}

function scoreLine(job: JobSummary): string | null {
  if (typeof job.score !== "number") {
    return null;
  }
  const band = job.band ? bandLabel(job.band as "strong" | "moderate" | "weak") : "unrated";
  return `${job.score.toFixed(1)} / 100 · ${band}`;
}

export interface AnalysisRow {
  id: string;
  href: string;
  state: AnalysisState;
  /** The analysis the page is showing — the list marks it. */
  current: boolean;
  /** The link text: the score and band when there is a report, else the state. */
  label: string;
  /** The second line: the progress while it runs, the error when it failed, otherwise empty. */
  detail: string;
  /** The API's ISO timestamp; the component formats it for the reader's locale. */
  createdAt: string;
}

export function analysisRows(
  jobs: readonly JobSummary[],
  currentJobId?: string,
): AnalysisRow[] {
  return jobs.map((job) => {
    const state = analysisState(job.status);
    const scored = state === "done" ? scoreLine(job) : null;
    const label = scored ?? `Analysis ${job.id.slice(0, 8)} · ${stateWord(state)}`;
    const detail =
      state === "failed"
        ? (job.error?.trim() ?? "") || FAILED_FALLBACK
        : state === "running"
          ? `${job.progress_pct}%`
          : "";
    return {
      id: job.id,
      href: `/analysis/${job.id}`,
      state,
      current: job.id === currentJobId,
      label,
      detail,
      createdAt: job.created_at,
    };
  });
}
