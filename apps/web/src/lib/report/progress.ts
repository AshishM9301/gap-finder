import type { JobPhase, ProgressState, ProgressStep } from "./view.ts";

/**
 * The running analysis, told honestly (T-049).
 *
 * The worker publishes a handful of events (`{step, status, message}`) and a few discrete percents
 * (15 → 35 → 65 → 75 → 85 → 100). The percent is **not** time, so the page answers three questions
 * instead of pretending to know progress: *is it alive?* (the pulse + the "still working" hint),
 * *what is it doing now?* (the current stage, named), and *how far along?* (the stage count and the
 * reported percent, never an invented one).
 *
 * The clock is injected — `progressView(state, { now })` — so the sentences are testable without
 * waiting and the model never reads `Date.now()` itself.
 */

/**
 * The product's own stages, in the order the pipeline emits them — the six `context.emit` stage
 * names in `apps/ai/app/services/pipeline.py` (`parsed-text`, `extract_profile`,
 * `extract_requirements`, `match`, `score`, `report`). `starting` and `done` are not stages: the
 * queue's preamble and the terminal tick, which `stageRows` filters out.
 */
export const ANALYSIS_STAGES = [
  { step: "parsed-text", label: "Reading the document" },
  { step: "extract_profile", label: "Extracting your experience" },
  { step: "extract_requirements", label: "Reading the job description" },
  { step: "match", label: "Matching the skills" },
  { step: "score", label: "Scoring the match" },
  { step: "report", label: "Writing the report" },
] as const;

/**
 * One analysis on a resume-shaped document now takes about this long (T-070's measurement; Q6's
 * acceptance target is **under a minute**, not the five-minute extraction T-049 was built around).
 * The loader's timings are sized against it.
 */
export const MEASURED_JOB_MS = 26_000;

/**
 * Nothing has arrived for this long **within the current stage** → the page says so instead of
 * looking frozen. It must stay **below** `MEASURED_JOB_MS`: a threshold longer than the job it
 * describes could only speak after the job had already finished. `progress.test.ts` asserts it.
 */
export const STALLED_AFTER_MS = 8_000;

/** The events that are not stages: the queue's preamble, and the terminal ticks. */
const EXTRA_LABELS: Record<string, string> = {
  starting: "Getting ready",
};

/**
 * The terminal ticks are not stages: the queue emits `done` / `failed` with the step name equal to
 * the status, and the api overwrites `job.step` with the literal `"failed"` — so neither names the
 * stage the job died in. The **trail** does, and that is what the failure card reads (T-049 rework).
 */
const TERMINAL_TICKS = new Set(["done", "failed", "cancelled"]);

export type StageState = "finished" | "current" | "failed";

/**
 * The classes each row state wears. The pulse is **only** on the current row (a soft 2 s breath,
 * never a spinner) and it is `motion-safe:` so a reader who asked for less motion gets none.
 */
export const ROW_CLASS: Record<StageState, string> = {
  current: "border-(--ink) bg-white motion-safe:animate-pulse",
  finished: "border-(--line) bg-white/60",
  failed: "border-red-300 bg-red-50",
};

/** The bar moves to its reported value instead of jumping; no motion for reduced-motion readers. */
export const BAR_TRANSITION =
  "transition-[width] duration-700 ease-out motion-reduce:transition-none";

/** A soft band over the bar while a step is running — `motion-safe:`, so it is opt-in. */
export const BAR_SHIMMER =
  "pointer-events-none absolute inset-0 bg-gradient-to-r from-transparent via-white/50 to-transparent motion-safe:animate-pulse";

export interface StageRow {
  seq: number;
  step: string;
  /** The human label for the stage, or the raw step name when the pipeline adds one we do not know. */
  label: string;
  message: string;
  state: StageState;
  at: number;
  ago: string;
}

export interface ProgressView {
  rows: StageRow[];
  current: StageRow | null;
  percent: number;
  /** "step 3 of 6" — the percent is not time, the stage is the story. */
  stepLabel: string;
  hint: string;
  stalled: boolean;
  /** Where a failed job died, and the sentence the failure card prints (never `job.step`). */
  failure: FailedAt | null;
}

/** The stage a failed job died in, with the sentence the card shows. */
export interface FailedAt {
  /** The pipeline's own step name, e.g. `extract_profile`. */
  step: string;
  /** The human label, e.g. "Extracting your experience". */
  label: string;
  /** The rendered sentence — tested here, printed by the card verbatim. */
  line: string;
}

/**
 * The step the job died in, from the **trail** — the last stage that was started and never
 * finished. The api's `job.step` is the literal `"failed"` by the time the page sees it, so it
 * cannot be the answer (T-051's trap, T-049's rework): the sentence the user reads is built here,
 * from the events, and the tests assert it.
 */
export function failureOf(state: ProgressState, phase: JobPhase): FailedAt | null {
  if (phase !== "failed") {
    return null;
  }
  const rows = stageRows(state, phase);
  const failed = [...rows].reverse().find((row) => row.state === "failed");
  if (!failed) {
    return null;
  }
  return {
    step: failed.step,
    label: failed.label,
    line: `It stopped at ${failed.step} — ${failed.label}.`,
  };
}

export interface ProgressOptions {
  /** Injected by the caller (the browser's clock); the model never calls `Date.now()`. */
  now: number;
  /** The percent the API reported on its last poll — never invented, never eased on its own. */
  percent: number;
  phase: JobPhase;
}

export function stageLabel(step: string): string {
  return ANALYSIS_STAGES.find((stage) => stage.step === step)?.label ?? EXTRA_LABELS[step] ?? step;
}

/** 1-based position of a pipeline step in the product's list; an unknown step reads as the first. */
function stagePosition(step: string): number {
  return Math.max(
    1,
    ANALYSIS_STAGES.findIndex((stage) => stage.step === step) + 1,
  );
}

export function formatAgo(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) {
    return "just now";
  }
  const seconds = Math.floor(ms / 1000);
  if (seconds < 2) {
    return "just now";
  }
  if (seconds < 60) {
    return `${seconds}s ago`;
  }
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return rest === 0 ? `${minutes}m ago` : `${minutes}m ${rest}s ago`;
}

/**
 * One row per **stage**, in the order the events first named it: `started` then `ok` for the same
 * step is one row whose state is "finished" and whose message is the latest one. The last row is
 * "current" only while the job is still running — a finished job has no current step. When the job
 * **failed**, the last stage that was started and never finished is the step it died in, and it is
 * marked `failed` (T-049 rework: the api's `job.step` is the literal `"failed"` and names nothing).
 */
export function stageRows(state: ProgressState, phase: JobPhase): StageRow[] {
  const latest = new Map<string, ProgressStep>();
  const order: string[] = [];
  for (const event of state.steps) {
    if (TERMINAL_TICKS.has(event.step)) {
      continue;
    }
    if (!latest.has(event.step)) {
      order.push(event.step);
    }
    latest.set(event.step, event);
  }

  const terminal = phase === "done" || phase === "failed" || phase === "cancelled";

  return order.map((step, index) => {
    const event = latest.get(step) as ProgressStep;
    const last = index === order.length - 1;
    let rowState: StageState;
    if (event.status === "failed") {
      rowState = "failed";
    } else if (event.status === "ok") {
      rowState = "finished";
    } else if (phase === "failed" && last) {
      // Started and never finished, and the job failed: this is where it died.
      rowState = "failed";
    } else {
      rowState = !terminal && last ? "current" : "finished";
    }
    return {
      seq: event.seq,
      step,
      label: stageLabel(step),
      message: event.message,
      state: rowState,
      at: event.at,
      ago: "",
    };
  });
}

export function progressView(state: ProgressState, options: ProgressOptions): ProgressView {
  const rows = stageRows(state, options.phase).map((row) => ({
    ...row,
    ago: formatAgo(options.now - row.at),
  }));
  const current = rows.find((row) => row.state === "current") ?? null;
  const percent = Math.max(0, Math.min(100, Math.round(options.percent)));

  // The count is the stage the user is **in**: the current one, or — between stages — the last one
  // that emitted. Before the first event it is the first stage, never the last: a queued job that
  // says "step 6 of 6" is the same lie as a progress bar that starts full.
  const total = ANALYSIS_STAGES.length;
  let position = 1;
  if (current !== null) {
    position = stagePosition(current.step);
  } else if (rows.length > 0) {
    position = stagePosition(rows[rows.length - 1].step);
  }
  const stepLabel = `step ${Math.min(position, total)} of ${total}`;

  const stalled = current !== null && options.now - current.at >= STALLED_AFTER_MS;

  let hint: string;
  if (options.phase === "done" || options.phase === "cancelled") {
    hint = "";
  } else if (rows.length === 0) {
    hint = "Waiting for the worker…";
  } else if (current === null) {
    hint = "Starting the next step…";
  } else if (stalled) {
    hint = `Still working on ${current.step} — this step takes a while.`;
  } else {
    hint = `Working on ${current.label.toLowerCase()}…`;
  }

  return { rows, current, percent, stepLabel, hint, stalled, failure: failureOf(state, options.phase) };
}
