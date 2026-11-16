import assert from "node:assert/strict";
import test from "node:test";

import { newJdRequest, newJdState } from "./new-jd.ts";

test("the same resume and a new JD become the job request", () => {
  assert.deepEqual(newJdRequest("doc-1", { mode: "text", text: "  We need Go.  " }), {
    document_id: "doc-1",
    jd_text: "We need Go.",
  });
});

test("the request is a job request, not an upload: no file, only the ids and the text", () => {
  const request = newJdRequest("doc-1", { mode: "text", text: "We need Go." });

  assert.ok(request);
  assert.deepEqual(Object.keys(request).sort(), ["document_id", "jd_text"]);
  assert.equal("file" in request, false);
});

test("the JD can also be an uploaded file — the wizard's other mode", () => {
  assert.deepEqual(newJdRequest("doc-1", { mode: "file", documentId: "doc-2" }), {
    document_id: "doc-1",
    jd_document_id: "doc-2",
  });
});

test("no request without a resume, and none without a usable JD", () => {
  assert.equal(newJdRequest(null, { mode: "text", text: "We need Go." }), null);
  assert.equal(newJdRequest(undefined, { mode: "text", text: "We need Go." }), null);
  assert.equal(newJdRequest("doc-1", null), null);
  assert.equal(newJdRequest("doc-1", { mode: "text", text: "   " }), null);
});

test("the button says why it cannot reuse the resume", () => {
  assert.equal(newJdState(null).enabled, false);
  assert.match(newJdState(null).reason ?? "", /resume/);
  assert.deepEqual(newJdState("doc-1"), { enabled: true, reason: null });
});
