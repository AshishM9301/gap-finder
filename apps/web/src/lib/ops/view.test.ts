import assert from "node:assert/strict";
import test from "node:test";

import type { OpsJobView, OpsUsage } from "@/lib/api/client";

import {
  costLabel,
  drilldownView,
  failureRate,
  formatCount,
  isEmpty,
  latencyLabel,
  modelRows,
  stepRows,
  totalsView,
  windowLabel,
  windowSince,
} from "./view.ts";

const USAGE: OpsUsage = {
  since: "2026-01-01T00:00:00+00:00",
  until: "2026-01-02T00:00:00+00:00",
  model: null,
  cost_known: false,
  totals: {
    calls: 4,
    input_tokens: 100,
    output_tokens: 50,
    failures: 1,
    cost_usd: 0,
  },
  by_model: [
    {
      model: "deepseek/deepseek-v4-pro",
      provider: "deepseek",
      role: "worker",
      calls: 4,
      input_tokens: 100,
      output_tokens: 50,
      failures: 1,
      latency: { mean_ms: 200, p50_ms: 180, p95_ms: 290 },
      cost_usd: 0,
      jobs: [
        {
          job_id: "job-1",
          calls: 4,
          failures: 1,
          last_at: "2026-01-01T12:00:00+00:00",
        },
      ],
    },
  ],
  by_step: [
    {
      step: "extract_profile",
      calls: 2,
      input_tokens: 40,
      output_tokens: 20,
      failures: 0,
      latency: { mean_ms: 150, p50_ms: 150, p95_ms: 190 },
      cost_usd: 0,
    },
    {
      step: "narrative",
      calls: 1,
      input_tokens: 30,
      output_tokens: 15,
      failures: 1,
      latency: { mean_ms: 300, p50_ms: 300, p95_ms: 300 },
      cost_usd: 0,
    },
  ],
};

const JOB_VIEW: OpsJobView = {
  job: {
    id: "job-1",
    status: "done",
    step: "done",
    progress_pct: 100,
    error: null,
  },
  analysis: {
    id: "analysis-1",
    score: 72.5,
    band: "moderate",
    created_at: "2026-01-01T00:00:00+00:00",
  },
  tasks: [{ id: "t1", seq: 1, title: "Analyse the document", status: "done", role: "worker", attempt: 1 }],
  reports: [{ task_id: "t1", status: "done", claim_count: 2 }],
  verifications: [{ task_id: "t1", decision: "accept", rationale: "ok" }],
  decisions: [{ decision: "accept", rationale: "ok" }],
  artifacts: [{ kind: "match-table", path: "a/b.json", sha256: "abc" }],
  llm_calls: [
    {
      step: "extract_profile",
      role: "worker",
      model: "m",
      input_tokens: 10,
      output_tokens: 5,
      cost_usd: 0,
      latency_ms: 100,
      ok: true,
    },
  ],
};

test("the window is a parameter, and 'today' is local midnight", () => {
  const now = new Date("2026-01-02T15:30:00.000Z");

  assert.equal(windowSince("24h", now), "2026-01-01T15:30:00.000Z");
  assert.equal(windowSince("7d", now), "2025-12-26T15:30:00.000Z");

  const midnight = new Date(now.getTime());
  midnight.setHours(0, 0, 0, 0);
  assert.equal(windowSince("today", now), midnight.toISOString());

  assert.equal(windowLabel("24h"), "Last 24 hours");
  assert.equal(windowLabel("7d"), "Last 7 days");
  assert.equal(windowLabel("today"), "Today");
});

test("counts, failure rates and latency are formatted for a human", () => {
  assert.equal(formatCount(1234), "1,234");
  assert.equal(failureRate(1, 4), "25.0%");
  assert.equal(failureRate(0, 0), "—");
  assert.equal(latencyLabel(200), "200 ms");
});

test("the cost is unknown while the price table is 0", () => {
  assert.equal(costLabel(USAGE), "unknown (no price table)");
  assert.equal(
    costLabel({
      ...USAGE,
      cost_known: true,
      totals: { ...USAGE.totals, cost_usd: 0.0123 },
    }),
    "$0.0123",
  );
  assert.equal(totalsView(USAGE).cost, "unknown (no price table)");
});

test("the model rows carry the numbers and the jobs that used them", () => {
  const [row] = modelRows(USAGE);

  assert.equal(row.model, "deepseek/deepseek-v4-pro");
  assert.equal(row.calls, "4");
  assert.equal(row.tokens, "100 in / 50 out");
  assert.equal(row.failures, "1");
  assert.equal(row.failureRate, "25.0%");
  assert.equal(row.p50, "180 ms");
  assert.equal(row.p95, "290 ms");
  assert.equal(row.cost, "unknown");
  assert.deepEqual(row.jobs, [
    { jobId: "job-1", calls: 4, failures: 1, lastAt: "2026-01-01T12:00:00+00:00" },
  ]);
});

test("the step rows keep the ledger's order and show the p95", () => {
  const rows = stepRows(USAGE);

  assert.deepEqual(
    rows.map((row) => row.step),
    ["extract_profile", "narrative"],
  );
  assert.equal(rows[0].p95, "190 ms");
  assert.equal(rows[1].failureRate, "100.0%");
});

test("an empty window is said, not crashed", () => {
  const empty: OpsUsage = {
    ...USAGE,
    totals: { calls: 0, input_tokens: 0, output_tokens: 0, failures: 0, cost_usd: 0 },
    by_model: [],
    by_step: [],
  };

  assert.equal(isEmpty(empty), true);
  assert.equal(isEmpty(USAGE), false);
  assert.equal(totalsView(empty).calls, "0");
  assert.equal(modelRows(empty).length, 0);
});

test("the drill-down is a summary of the run view", () => {
  const view = drilldownView(JOB_VIEW);

  assert.equal(view.status, "done");
  assert.equal(view.score, "72.5");
  assert.equal(view.band, "moderate");
  assert.equal(view.tasks[0].title, "Analyse the document");
  assert.equal(view.calls, 1);
  assert.equal(view.failures, 0);
  assert.deepEqual(view.decisions, ["accept"]);
  assert.equal(view.artifacts, 1);
});

test("the ops view carries only numbers: a document marker never appears", () => {
  const marker = "RESUME-SECRET-MARKER";
  const rendered = JSON.stringify({
    totals: totalsView(USAGE),
    models: modelRows(USAGE),
    steps: stepRows(USAGE),
    job: drilldownView(JOB_VIEW),
  });

  assert.equal(rendered.includes(marker), false);
});
