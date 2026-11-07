import assert from "node:assert/strict";
import test from "node:test";

import { buildJobRequest } from "./jobs.ts";

test("pasted text becomes a jd_text request", () => {
  assert.deepEqual(buildJobRequest("doc-1", { mode: "text", text: "  We need Go.  " }), {
    document_id: "doc-1",
    jd_text: "We need Go.",
  });
});

test("an uploaded JD file becomes a jd_document_id request", () => {
  assert.deepEqual(buildJobRequest("doc-1", { mode: "file", documentId: "doc-2" }), {
    document_id: "doc-1",
    jd_document_id: "doc-2",
  });
});

test("no request until both a resume and a JD exist", () => {
  assert.equal(buildJobRequest(null, { mode: "text", text: "x" }), null);
  assert.equal(buildJobRequest("doc-1", null), null);
});

test("blank pasted text is treated as no JD", () => {
  assert.equal(buildJobRequest("doc-1", { mode: "text", text: "   " }), null);
});
