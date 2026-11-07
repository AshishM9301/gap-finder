import assert from "node:assert/strict";
import test from "node:test";

import { canAdvance, nextStep, previousStep } from "./wizard.ts";

test("step 1 requires an uploaded resume", () => {
  assert.equal(canAdvance(1, { resumeReady: false, jdReady: true }), false);
  assert.equal(canAdvance(1, { resumeReady: true, jdReady: false }), true);
});

test("step 2 requires a JD (pasted or uploaded)", () => {
  assert.equal(canAdvance(2, { resumeReady: true, jdReady: false }), false);
  assert.equal(canAdvance(2, { resumeReady: false, jdReady: true }), true);
});

test("step 3 is the analyse step; nothing follows it", () => {
  assert.equal(canAdvance(3, { resumeReady: true, jdReady: true }), false);
});

test("forward and back move through the three steps", () => {
  assert.equal(nextStep(1), 2);
  assert.equal(nextStep(2), 3);
  assert.equal(nextStep(3), 3);
  assert.equal(previousStep(3), 2);
  assert.equal(previousStep(2), 1);
  assert.equal(previousStep(1), 1);
});
