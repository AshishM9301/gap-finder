import assert from "node:assert/strict";
import test from "node:test";

import { loadStatus, toStatusView, unreachableStatus } from "./status.ts";

test("a successful read keeps the four states", async () => {
  const view = await loadStatus(
    async () => ({ api: "ok", db: "ok", redis: "down", ai: "unknown" }),
    "2026-11-08T00:00:00Z",
  );

  assert.deepEqual(view, {
    api: "ok",
    db: "ok",
    redis: "down",
    ai: "unknown",
    reachable: true,
    checkedAt: "2026-11-08T00:00:00Z",
  });
});

test("a failed request degrades to api down and unknown dependencies, never a crash", async () => {
  const view = await loadStatus(
    async () => {
      throw new Error("api unreachable");
    },
    "2026-11-08T00:00:00Z",
  );

  assert.deepEqual(view, unreachableStatus("2026-11-08T00:00:00Z"));
  assert.equal(view.api, "down");
  assert.equal(view.db, "unknown");
  assert.equal(view.reachable, false);
});

test("the fallback is a plain value with no address", () => {
  const view = toStatusView({ api: "ok", db: "ok", redis: "ok", ai: "ok" }, "now");
  assert.equal(view.reachable, true);
  assert.equal(JSON.stringify(unreachableStatus()).includes("http"), false);
});
