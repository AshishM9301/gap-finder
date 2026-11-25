import type { OpsJobView, OpsScan, OpsUsage } from "@/lib/api/client";

/**
 * The /ops view model. Tokens and calls are the primary figures — the price table is `0`
 * ("unknown") until the operator sets it, so the page never prints a fake "$0.00 spent".
 *
 * The scan block is the second figure set (T-070): its three rates have a denominator that may be
 * zero, and `null` means "nothing to divide by", which the page prints as "—", never as 0 %.
 */

export type OpsWindow = "24h" | "7d" | "today";

export function windowLabel(kind: OpsWindow): string {
  if (kind === "today") return "Today";
  if (kind === "7d") return "Last 7 days";
  return "Last 24 hours";
}

/** The ISO timestamp the api's `since` takes. "Today" is local midnight. */
export function windowSince(kind: OpsWindow, now: Date = new Date()): string {
  if (kind === "today") {
    const midnight = new Date(now.getTime());
    midnight.setHours(0, 0, 0, 0);
    return midnight.toISOString();
  }
  const hours = kind === "7d" ? 24 * 7 : 24;
  return new Date(now.getTime() - hours * 60 * 60 * 1000).toISOString();
}

export function formatCount(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

export function failureRate(failures: number, calls: number): string {
  if (calls === 0) return "—";
  return `${((failures / calls) * 100).toFixed(1)}%`;
}

export function latencyLabel(ms: number): string {
  return `${Math.round(ms).toLocaleString("en-US")} ms`;
}

export function costLabel(usage: OpsUsage): string {
  return usage.cost_known
    ? `$${usage.totals.cost_usd.toFixed(4)}`
    : "unknown (no price table)";
}

export function isEmpty(usage: OpsUsage): boolean {
  return usage.totals.calls === 0 || usage.by_model.length === 0;
}

/** A rate the ai service computed, as a percentage — or "—" when the denominator was zero. */
export function rateLabel(rate: number | null | undefined): string {
  if (rate === null || rate === undefined) return "—";
  return `${(rate * 100).toFixed(1)}%`;
}

export interface ScanRate {
  /** The percentage, or "—" when nothing was measured. */
  value: string;
  /** The counts behind it, so the ratio can be checked at a glance. */
  hint: string;
}

export interface ScanView {
  /** False when the window holds no scan rows — the page says so instead of printing 0 of 0. */
  available: boolean;
  scans: string;
  requirements: string;
  catalogueHit: ScanRate;
  ambiguity: ScanRate;
  unmatched: ScanRate;
}

/**
 * The scan's four diagnostics, formatted. Every number is the ai service's; nothing is derived
 * here except the percentage string. An ai service older than T-070 sends no block at all, and
 * that reads exactly like an empty window.
 */
export function scanView(scan: OpsScan | undefined): ScanView {
  const scans = scan?.scans ?? 0;
  const requirements = scan?.requirements ?? 0;
  const catalogueHits = scan?.catalogue_hits ?? 0;
  const matched = scan?.matched ?? 0;
  const ambiguous = scan?.ambiguous ?? 0;
  const tokens = scan?.tokens ?? 0;
  const unmatched = scan?.unmatched_tokens ?? 0;

  return {
    available: scans > 0,
    scans: formatCount(scans),
    requirements: formatCount(requirements),
    catalogueHit: {
      value: rateLabel(scan?.catalogue_hit_rate),
      hint: `${formatCount(catalogueHits)} of ${formatCount(
        requirements,
      )} requirements the catalogue named`,
    },
    ambiguity: {
      value: rateLabel(scan?.ambiguity_rate),
      hint: `${formatCount(ambiguous)} of ${formatCount(
        matched,
      )} matched skills needed a judgement`,
    },
    unmatched: {
      value: rateLabel(scan?.unmatched_token_rate),
      hint: `${formatCount(unmatched)} of ${formatCount(
        tokens,
      )} resume terms outside the catalogue`,
    },
  };
}

export interface ModelRow {
  model: string;
  provider: string;
  role: string;
  calls: string;
  tokens: string;
  failures: string;
  failureRate: string;
  p50: string;
  p95: string;
  cost: string;
  jobs: Array<{ jobId: string; calls: number; failures: number; lastAt: string | null }>;
}

export function modelRows(usage: OpsUsage): ModelRow[] {
  return usage.by_model.map((row) => ({
    model: row.model,
    provider: row.provider,
    role: row.role,
    calls: formatCount(row.calls),
    tokens: `${formatCount(row.input_tokens)} in / ${formatCount(row.output_tokens)} out`,
    failures: formatCount(row.failures),
    failureRate: failureRate(row.failures, row.calls),
    p50: latencyLabel(row.latency.p50_ms),
    p95: latencyLabel(row.latency.p95_ms),
    cost: usage.cost_known ? `$${row.cost_usd.toFixed(4)}` : "unknown",
    jobs: row.jobs.map((job) => ({
      jobId: job.job_id,
      calls: job.calls,
      failures: job.failures,
      lastAt: job.last_at,
    })),
  }));
}

export interface StepRow {
  step: string;
  calls: string;
  tokens: string;
  failures: string;
  failureRate: string;
  mean: string;
  p50: string;
  p95: string;
}

export function stepRows(usage: OpsUsage): StepRow[] {
  return usage.by_step.map((row) => ({
    step: row.step,
    calls: formatCount(row.calls),
    tokens: `${formatCount(row.input_tokens)} in / ${formatCount(row.output_tokens)} out`,
    failures: formatCount(row.failures),
    failureRate: failureRate(row.failures, row.calls),
    mean: latencyLabel(row.latency.mean_ms),
    p50: latencyLabel(row.latency.p50_ms),
    p95: latencyLabel(row.latency.p95_ms),
  }));
}

export interface TotalsView {
  calls: string;
  tokens: string;
  failures: string;
  failureRate: string;
  cost: string;
}

export function totalsView(usage: OpsUsage): TotalsView {
  return {
    calls: formatCount(usage.totals.calls),
    tokens: `${formatCount(usage.totals.input_tokens)} in / ${formatCount(
      usage.totals.output_tokens,
    )} out`,
    failures: formatCount(usage.totals.failures),
    failureRate: failureRate(usage.totals.failures, usage.totals.calls),
    cost: costLabel(usage),
  };
}

export interface DrilldownView {
  jobId: string;
  status: string;
  step: string;
  error: string | null;
  score: string | null;
  band: string | null;
  tasks: Array<{ title: string; status: string; role: string }>;
  calls: number;
  failures: number;
  decisions: string[];
  artifacts: number;
}

/** The drill-down is a summary of the admin run view — no document content exists in it. */
export function drilldownView(view: OpsJobView): DrilldownView {
  return {
    jobId: view.job.id,
    status: view.job.status,
    step: view.job.step,
    error: view.job.error,
    score: view.analysis ? String(view.analysis.score) : null,
    band: view.analysis?.band ?? null,
    tasks: view.tasks.map((task) => ({
      title: task.title,
      status: task.status,
      role: task.role,
    })),
    calls: view.llm_calls.length,
    failures: view.llm_calls.filter((call) => !call.ok).length,
    decisions: view.decisions.map((decision) => decision.decision),
    artifacts: view.artifacts.length,
  };
}
