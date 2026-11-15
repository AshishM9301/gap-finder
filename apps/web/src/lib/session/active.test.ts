import assert from "node:assert/strict";
import test from "node:test";

import {
  clearSessionActive,
  hasActiveSession,
  markSessionActive,
  onSessionActiveChange,
} from "./active.ts";

test("without a browser there is no session and nothing throws", () => {
  assert.equal(hasActiveSession(), false);
  markSessionActive();
  assert.equal(hasActiveSession(), false);
  const unsubscribe = onSessionActiveChange(() => undefined);
  unsubscribe();
  clearSessionActive();
});
