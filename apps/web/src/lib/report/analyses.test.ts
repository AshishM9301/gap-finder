import assert from "node:assert/strict";
import test from "node:test";

import type { JobSummary } from "../api/client.ts";
import { analysisRows, analysisState, stateWord } from "./analyses.ts";

function job(overrides: Partial<JobSummary> = {}): JobSummary {
  return {
    id: "11111111-2222-3333-4444-555555555555",
    status: "done",
    step: "done",
    progress_pct: 100,
    score: 72.5,
    band: "moderate",
    error: null,
    created_at: "2026-01-01T00:00:00+00:00",
    ...overrides,
  };
}

test("a finished analysis shows its score and band, and links to its report", () => {
  const [row] = analysisRows([job()]);

  assert.equal(row.label, "72.5 / 100 · Moderate fit");
  assert.equal(row.href, "/analysis/11111111-2222-3333-4444-555555555555");
  assert.equal(row.state, "done");
  assert.equal(row.detail, "");
});

test("a running analysis shows its progress", () => {
  const [row] = analysisRows([
    job({ status: "running", step: "extract_profile", progress_pct: 40, score: null, band: null }),
  ]);

  assert.equal(row.state, "running");
  assert.equal(row.detail, "40%");
  assert.match(row.label, /in progress/);
});

test("a failed analysis shows the api's fixed sentence", () => {
  const [row] = analysisRows([
    job({ status: "failed", score: null, band: null, error: "The analysis was interrupted twice." }),
  ]);

  assert.equal(row.state, "failed");
  assert.equal(row.detail, "The analysis was interrupted twice.");
});

test("a failed analysis with no message still says something true", () => {
  const [row] = analysisRows([job({ status: "failed", error: null })]);

  assert.equal(row.detail, "The analysis failed.");
});

test("a done analysis with no score is labelled by its state, never by an invented number", () => {
  const [row] = analysisRows([job({ score: null, band: null })]);

  assert.doesNotMatch(row.label, /\/ 100/);
  assert.match(row.label, /done/);
});

test("the order is the payload's (newest first) and the open job is marked", () => {
  const rows = analysisRows([job({ id: "b" }), job({ id: "a" })], "a");

  assert.deepEqual(
    rows.map((row) => row.id),
    ["b", "a"],
  );
  assert.deepEqual(
    rows.map((row) => row.current),
    [false, true],
  );
});

test("an empty session is an empty list, not a crash", () => {
  assert.deepEqual(analysisRows([]), []);
});

test("the states are the ones the api can report", () => {
  assert.equal(analysisState("queued"), "running");
  assert.equal(analysisState("running"), "running");
  assert.equal(analysisState("done"), "done");
  assert.equal(analysisState("failed"), "failed");
  assert.equal(analysisState("cancelled"), "cancelled");
  assert.equal(stateWord("cancelled"), "cancelled");
});
