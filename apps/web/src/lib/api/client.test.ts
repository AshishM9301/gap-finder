import assert from "node:assert/strict";
import test from "node:test";

import { ApiError, health, request, resolveBaseUrl } from "./client.ts";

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
