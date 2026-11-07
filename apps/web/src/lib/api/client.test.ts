import assert from "node:assert/strict";
import test from "node:test";

import { ApiError, SESSION_END_PATH, createJob, endSession, health, request, resolveBaseUrl, uploadDocument } from "./client.ts";

test("server base URL comes from the trusted internal URL", () => {
  assert.equal(resolveBaseUrl({ server: true, internalUrl: "http://api:8000" }), "http://api:8000");
});

test("a trailing slash is trimmed", () => {
  assert.equal(resolveBaseUrl({ server: true, internalUrl: "http://api:8000/" }), "http://api:8000");
});

test("browser base URL is same-origin so the Next rewrite proxies it", () => {
  assert.equal(resolveBaseUrl({ server: false }), "");
});

test("a successful response is parsed", async () => {
  const fetchImpl = async () =>
    new Response(JSON.stringify({ status: "ok", db: "ok", redis: "ok" }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });

  const result = await health({ baseUrl: "http://api.test", fetchImpl: fetchImpl as typeof fetch });

  assert.deepEqual(result, { status: "ok", db: "ok", redis: "ok" });
});

test("an error envelope becomes an ApiError with the stable code", async () => {
  const fetchImpl = async () =>
    new Response(JSON.stringify({ error: { code: "service_unavailable", message: "Unavailable: database." } }), {
      status: 503,
      headers: { "content-type": "application/json", "x-request-id": "abc123" },
    });

  await assert.rejects(
    request("http://ignored/api/v1/health", {
      baseUrl: "http://api.test",
      fetchImpl: fetchImpl as typeof fetch,
    }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 503);
      assert.equal(error.code, "service_unavailable");
      assert.equal(error.message, "Unavailable: database.");
      assert.equal(error.requestId, "abc123");
      return true;
    },
  );
});

test("a non-JSON error falls back to http_error", async () => {
  const fetchImpl = async () => new Response("<html>bad gateway</html>", { status: 502 });

  await assert.rejects(
    request("/api/v1/health", { baseUrl: "http://api.test", fetchImpl: fetchImpl as typeof fetch }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 502);
      assert.equal(error.code, "http_error");
      return true;
    },
  );
});

test("uploadDocument sends multipart to the documents endpoint", async () => {
  let capturedUrl = "";
  let capturedInit: RequestInit | undefined;
  const fetchImpl = async (input: RequestInfo | URL, init?: RequestInit) => {
    capturedUrl = String(input);
    capturedInit = init;
    return new Response(
      JSON.stringify({
        id: "doc-1",
        kind: "resume",
        filename: "cv.pdf",
        mime: "application/pdf",
        size_bytes: 3,
        sha256: "a".repeat(64),
      }),
      { status: 201, headers: { "content-type": "application/json" } },
    );
  };

  const file = new File([new Uint8Array([1, 2, 3])], "cv.pdf", { type: "application/pdf" });
  const uploaded = await uploadDocument(file, "resume", {
    baseUrl: "http://api.test",
    fetchImpl: fetchImpl as typeof fetch,
  });

  assert.equal(uploaded.id, "doc-1");
  assert.equal(capturedUrl, "http://api.test/api/v1/documents");
  assert.equal(capturedInit?.method, "POST");

  const body = capturedInit?.body;
  assert.ok(body instanceof FormData);
  assert.equal(body.get("kind"), "resume");
  assert.equal((body.get("file") as File).name, "cv.pdf");
  // The browser must set the boundary; a manual content-type would break the upload.
  assert.equal(new Headers(capturedInit?.headers).get("content-type"), null);
});

test("endSession deletes the session", async () => {
  let capturedUrl = "";
  let capturedMethod = "";
  const fetchImpl = async (input: RequestInfo | URL, init?: RequestInit) => {
    capturedUrl = String(input);
    capturedMethod = init?.method ?? "";
    return new Response(JSON.stringify({ deleted: true, documents_deleted: 2 }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };

  const result = await endSession({
    baseUrl: "http://api.test",
    fetchImpl: fetchImpl as typeof fetch,
  });

  assert.deepEqual(result, { deleted: true, documents_deleted: 2 });
  assert.equal(capturedMethod, "DELETE");
  assert.equal(capturedUrl, "http://api.test/api/v1/session");
});

test("createJob posts the JSON job request", async () => {
  let capturedInit: RequestInit | undefined;
  const fetchImpl = async (_input: RequestInfo | URL, init?: RequestInit) => {
    capturedInit = init;
    return new Response(JSON.stringify({ id: "job-1", status: "queued" }), {
      status: 202,
      headers: { "content-type": "application/json" },
    });
  };

  const payload = { document_id: "doc-1", jd_text: "We need Go." };
  const job = await createJob(payload, {
    baseUrl: "http://api.test",
    fetchImpl: fetchImpl as typeof fetch,
  });

  assert.deepEqual(job, { id: "job-1", status: "queued" });
  assert.equal(capturedInit?.method, "POST");
  assert.equal(new Headers(capturedInit?.headers).get("content-type"), "application/json");
  assert.deepEqual(JSON.parse(String(capturedInit?.body)), payload);
});

test("the beacon path is the POST endpoint", () => {
  assert.equal(SESSION_END_PATH, "/api/v1/session/end");
});
