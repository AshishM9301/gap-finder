import assert from "node:assert/strict";
import test from "node:test";

import type { JobPhase, ProgressState, ProgressStep } from "./view.ts";
import {
  ANALYSIS_STAGES,
  BAR_SHIMMER,
  BAR_TRANSITION,
  MEASURED_JOB_MS,
  ROW_CLASS,
  STALLED_AFTER_MS,
  formatAgo,
  progressView,
  stageLabel,
  stageRows,
} from "./progress.ts";

function step(
  seq: number,
  name: string,
  status = "ok",
  message = "…",
  at = 0,
): ProgressStep {
  return { seq, step: name, status, message, at };
}

function state(steps: ProgressStep[], phase: JobPhase = "running"): ProgressState {
  return {
    lastSeq: steps.length === 0 ? 0 : steps[steps.length - 1].seq,
    steps,
    percent: 0,
    phase,
  };
}

test("one row per stage: started + ok collapse, and the latest message wins", () => {
  const rows = stageRows(
    state([
      step(1, "parsed-text", "started", "Reading the document."),
      step(2, "parsed-text", "ok", "Document parsed."),
      step(3, "extract_profile", "started", "Extracting."),
    ]),
    "running",
  );

  assert.deepEqual(
    rows.map((row) => row.step),
    ["parsed-text", "extract_profile"],
  );
  assert.equal(rows[0].state, "finished");
  assert.equal(rows[0].message, "Document parsed.");
  assert.equal(rows[0].label, "Reading the document");
  assert.equal(rows[1].state, "current");
});

test("a finished job has no current row, and every finished stage says so", () => {
  const rows = stageRows(
    state(
      [
        step(1, "parsed-text", "ok", "Document parsed."),
        step(2, "extract_profile", "ok", "Profile extracted."),
        step(3, "report", "ok", "Report ready."),
      ],
      "done",
    ),
    "done",
  );

  assert.equal(rows.length, 3);
  assert.ok(rows.every((row) => row.state === "finished"));
});

test("a failed stage is marked failed, even when its event is not the last one", () => {
  const rows = stageRows(
    state([step(1, "parsed-text", "ok"), step(2, "extract_profile", "failed", "Stopped.")], "failed"),
    "failed",
  );

  assert.equal(rows[1].state, "failed");
  assert.equal(rows[0].state, "finished");
});

test("the step count is the stage, not the percent", () => {
  const view = progressView(
    state([step(1, "parsed-text", "ok"), step(2, "extract_profile", "started", "Extracting.", 0)]),
    { now: 0, percent: 35, phase: "running" },
  );

  assert.equal(view.stepLabel, "step 2 of 6");
  assert.equal(ANALYSIS_STAGES.length, 6);
});

test("the stages are the pipeline's own six, in the order it emits them", () => {
  assert.deepEqual(
    ANALYSIS_STAGES.map((stage) => stage.step),
    ["parsed-text", "extract_profile", "extract_requirements", "match", "score", "report"],
  );
});

test("the stall threshold is shorter than the job it describes", () => {
  // The page must not wait longer than a whole analysis to say a stage is slow: the sentence would
  // only be true after the job had already finished (T-070).
  assert.ok(
    STALLED_AFTER_MS < MEASURED_JOB_MS,
    `a ${STALLED_AFTER_MS} ms stall against a ${MEASURED_JOB_MS} ms job speaks too late`,
  );
});

test("a queued job counts from the first stage, not the last", () => {
  const waiting = progressView(state([]), { now: 0, percent: 0, phase: "queued" });

  assert.equal(waiting.stepLabel, "step 1 of 6");
});

test("between stages the count is the stage just finished", () => {
  const between = progressView(
    state([step(1, "parsed-text", "ok"), step(2, "extract_profile", "ok")]),
    { now: 0, percent: 65, phase: "running" },
  );

  assert.equal(between.current, null);
  assert.equal(between.stepLabel, "step 2 of 6");
});

test("the current step is named, and a stall gets a fixed sentence", () => {
  const steps = [step(1, "parsed-text", "ok"), step(2, "extract_profile", "started", "Extracting.", 1000)];

  const fresh = progressView(state(steps), { now: 1000 + 5_000, percent: 35, phase: "running" });
  assert.equal(fresh.stalled, false);
  assert.equal(fresh.current?.step, "extract_profile");
  assert.equal(fresh.hint, "Working on extracting your experience…");

  const stalled = progressView(state(steps), {
    now: 1000 + STALLED_AFTER_MS,
    percent: 35,
    phase: "running",
  });
  assert.equal(stalled.stalled, true);
  assert.equal(stalled.hint, "Still working on extract_profile — this step takes a while.");
});

test("an empty log waits for the worker, and a completed run has no hint", () => {
  const waiting = progressView(state([]), { now: 0, percent: 0, phase: "queued" });
  assert.equal(waiting.hint, "Waiting for the worker…");
  assert.deepEqual(waiting.rows, []);
  assert.equal(waiting.current, null);

  const done = progressView(
    state([step(1, "report", "ok", "Report ready.")], "done"),
    { now: 0, percent: 100, phase: "done" },
  );
  assert.equal(done.hint, "");
  assert.equal(done.stepLabel, "step 6 of 6");
});

test("the percent is what the API reported — clamped, never invented", () => {
  const base = state([step(1, "extract_profile", "started", "Extracting.", 0)]);

  assert.equal(progressView(base, { now: 0, percent: 35, phase: "running" }).percent, 35);
  assert.equal(progressView(base, { now: 0, percent: 150, phase: "running" }).percent, 100);
  assert.equal(progressView(base, { now: 0, percent: -5, phase: "running" }).percent, 0);
});

test("the ago label is the browser's clock, and it never goes back in time", () => {
  assert.equal(formatAgo(0), "just now");
  assert.equal(formatAgo(1_500), "just now");
  assert.equal(formatAgo(12_000), "12s ago");
  assert.equal(formatAgo(60_000), "1m ago");
  assert.equal(formatAgo(125_000), "2m 5s ago");
  assert.equal(formatAgo(-5), "just now");
});

test("the pulse is only on the current row", () => {
  assert.match(ROW_CLASS.current, /motion-safe:animate-pulse/);
  assert.doesNotMatch(ROW_CLASS.finished, /animate-pulse/);
  assert.doesNotMatch(ROW_CLASS.failed, /animate-pulse/);
});

test("the queue's preamble is named, and the terminal tick is not a stage", () => {
  const rows = stageRows(
    state([step(1, "starting", "started", "Job started."), step(2, "done", "ok", "Analysis complete.")], "done"),
    "done",
  );

  assert.deepEqual(
    rows.map((row) => row.label),
    ["Getting ready"],
  );
  assert.equal(stageLabel("extract_profile"), "Extracting your experience");
});

test("a failed job names the stage it died in, never the api's literal 'failed'", () => {
  // The real sequence the queue emits: the failing stage started and never finished, then the
  // terminal tick carries step="failed" — which is also what `job.step` becomes.
  const events = [
    step(1, "starting", "started", "Job started."),
    step(2, "starting", "ok", "Job started."),
    step(3, "parsed-text", "started", "Reading the document."),
    step(4, "parsed-text", "ok", "Document parsed."),
    step(5, "extract_profile", "started", "Extracting the candidate profile."),
    step(6, "failed", "failed", "The analysis failed."),
  ];
  const view = progressView(state(events, "failed"), { now: 0, percent: 100, phase: "failed" });

  assert.deepEqual(
    view.rows.map((row) => [row.step, row.state]),
    [
      ["starting", "finished"],
      ["parsed-text", "finished"],
      ["extract_profile", "failed"],
    ],
  );
  assert.equal(view.current, null);
  assert.ok(view.failure);
  assert.equal(view.failure.step, "extract_profile");
  assert.equal(view.failure.label, "Extracting your experience");
  // THE SENTENCE THE CARD PRINTS — asserted here, not in the source.
  assert.equal(view.failure.line, "It stopped at extract_profile — Extracting your experience.");
  assert.doesNotMatch(view.failure.line, /at failed/);
});

test("a failure before any stage started has no step to name", () => {
  const view = progressView(
    state([step(1, "failed", "failed", "The analysis failed.")], "failed"),
    { now: 0, percent: 100, phase: "failed" },
  );

  assert.deepEqual(view.rows, []);
  assert.equal(view.failure, null);
});

test("only a failed job has a failure line", () => {
  const rows = [step(1, "extract_profile", "started", "Extracting.", 0)];

  assert.equal(progressView(state(rows), { now: 0, percent: 35, phase: "running" }).failure, null);
  assert.equal(
    progressView(state(rows, "cancelled"), { now: 0, percent: 35, phase: "cancelled" }).failure,
    null,
  );
});

test("the bar transitions to its value and the shimmer is motion-safe", () => {
  assert.match(BAR_TRANSITION, /transition-\[width\]/);
  assert.match(BAR_TRANSITION, /motion-reduce:transition-none/);
  // The animation class is `motion-safe:` — a reduced-motion reader gets a still band.
  assert.match(BAR_SHIMMER, /\bmotion-safe:animate-pulse\b/);
  assert.doesNotMatch(BAR_SHIMMER.replace("motion-safe:animate-pulse", ""), /animate-/);
});
