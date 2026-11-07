# API

The HTTP contract. The browser talks **only** to `apps/api`. The AI service is internal.

- Base URL (dev): `http://localhost:8000/api/v1`
- Auth: **none in v1**. The session cookie (httpOnly, `SameSite=Lax`) identifies the session.
- Errors: `{"error": {"code": "machine_readable_code", "message": "human sentence"}}` with the right
  HTTP status. Never an HTML error page, never a stack trace.
- Every response that can fail has a documented status code. `404` for missing, `409` for a state
  conflict, `413` for a too-large upload, `415` for a wrong file type, `429` for a rate limit.

---

## 1. `apps/api` — the public API

### Health

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/v1/health` | public | liveness + db/redis reachability, service name/version |
| GET | `/api/v1/ready` | public | readiness — 200 only when the service can serve a request |

### Session

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/session` | public | create a session (normally created implicitly by the first upload) → `{id, created_at, delete_after}` |
| GET | `/api/v1/session` | cookie | current session state → `{id, created_at, last_seen_at, delete_after, status, document_count}` |
| POST | `/api/v1/session/extend` | cookie | slide `delete_after` forward (the "keep alive" button) |
| POST | `/api/v1/session/end` | cookie | **the browser beacon** — same effect as `DELETE /session`, but POST so `navigator.sendBeacon` can call it |
| DELETE | `/api/v1/session` | cookie | **delete everything now** → `{deleted: true, documents_deleted: n}` |

> `DELETE /session` is idempotent. A second call returns `{deleted: true, documents_deleted: 0}`.
>
> **The beacon endpoint.** `navigator.sendBeacon` can only **POST**, so the browser's `pagehide`
> beacon calls `POST /api/v1/session/end`. It takes **no body, no CSRF token and no content type**,
> and it does exactly what `DELETE /api/v1/session` does. It is safe against a cross-site request:
> the session cookie is `SameSite=Lax`, so the browser does not attach it to a cross-site POST — and
> a request without the cookie deletes nothing.

### Documents

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/documents` | cookie | multipart upload → `{id, kind, filename, mime, size_bytes, sha256}` |
| GET | `/api/v1/documents/{id}` | cookie | metadata only (never the bytes) |
| DELETE | `/api/v1/documents/{id}` | cookie | delete one document + its file |

**Upload rules** — enforced server-side, never trusted from the client:
- max **10 MB** per file → `413`
- allowed types by **sniffed magic bytes**: PDF, DOCX, TXT, MD → `415` otherwise
- filename is sanitised and never used to build a path
- the same bytes uploaded twice return the existing `sha256` (dedupe within a session)

### Jobs

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/jobs` | cookie | `{document_id, jd_text?, jd_document_id?}` → `202` `{id, status: "queued"}` |
| GET | `/api/v1/jobs/{id}` | cookie | `{id, status, step, progress_pct, error?, created_at, finished_at}` |
| GET | `/api/v1/jobs/{id}/result` | cookie | the full report (the `analyses.payload` shape) or `409` while it is still running |
| GET | `/api/v1/jobs/{id}/events` | cookie | **SSE** stream of `job_events` (see §3) |
| GET | `/api/v1/jobs/{id}/download` | cookie | the report as a file: `?format=md` or `?format=json` |
| POST | `/api/v1/jobs/{id}/cancel` | cookie | best-effort cancel → `409` if already finished |

`POST /jobs` validation:
- exactly one of `jd_text` / `jd_document_id` → `422`
- `jd_text` max **20 000 characters** → `413`
- the document must belong to the calling session → `404`

### Admin (local only, no auth in v1 — bind to localhost)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/v1/admin/sessions` | local | live sessions with counts and ages (no content) |
| POST | `/api/v1/admin/sessions/{id}/purge` | local | force a purge (the janitor, on demand) |
| GET | `/api/v1/admin/janitor` | local | janitor state: last sweep, rows swept, failures |

---

## 2. `apps/ai` — internal

Base URL (dev): `http://localhost:8001`. **Never exposed to the browser.**

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/ready` | readiness (db + redis reachable) |
| POST | `/internal/jobs` | create + enqueue a job (the API normally enqueues straight to Redis; this endpoint is the fallback and the contract for the request body) |
| GET | `/internal/jobs/{id}` | job status |
| GET | `/internal/jobs/{id}/result` | the report payload |
| GET | `/internal/jobs/{id}/events?after=<seq>` | the events after a sequence number (the API polls this if pub/sub is down) |
| POST | `/internal/sessions/{id}/purge` | **delete every row and artefact of a session** → `{rows_deleted: n, files_deleted: n}` |
| GET | `/admin/usage?days=7` | spend, tokens, latency and failures per model/role/step |
| GET | `/admin/jobs/{id}` | the full run: every task, report, verification, decision, artefact, model call |
| POST | `/admin/jobs/{id}/replay` | re-run the same input with a different model or prompt version → a second job; the two reports can be diffed |
| GET | `/admin/health` | provider reachability, rate-limit status, queue depth |

---

## 3. The SSE stream

`GET /api/v1/jobs/{id}/events` → `text/event-stream`.

Each message is a `job_events` row:

```
event: progress
id: 42
data: {"job_id":"…","seq":42,"step":"extract_requirements","status":"ok","message":"Requirements extracted","payload":{"skills":18}}
```

| event | when |
|---|---|
| `progress` | a step started / finished / failed |
| `done` | the job finished — `payload.result_ready = true` |
| `error` | the job failed — `payload.code`, `payload.retryable` |
| `keepalive` | every 15 s of silence so proxies don't drop the connection |

Rules:
- `id:` is the `seq` → the browser can resume with `Last-Event-ID` after a reconnect.
- If the API loses the Redis pub/sub connection it falls back to polling
  `GET /internal/jobs/{id}/events?after=<seq>` every second.
- The stream closes when the job reaches a terminal state.

---

## 4. The report shape

The object returned by `GET /jobs/{id}/result`. The same shape is stored in `analyses.payload` and
written to `report.json`.

```json
{
  "job_id": "…",
  "score": 72.0,
  "band": "moderate",
  "factors": {
    "required_coverage": 0.71,
    "nice_to_have": 0.5,
    "experience_fit": 0.8,
    "experience_delta": 0,
    "seniority_delta": 0,
    "cert_gate": 1.0
  },
  "matched": [
    {"skill": "postgresql", "jd_evidence": "…the exact JD line…", "doc_evidence": "…the exact document line…"}
  ],
  "missing": [
    {"skill": "kubernetes", "importance": 0.8, "required": true,
     "jd_evidence": "…", "doc_evidence": null,
     "courses": [{"name": "…", "provider": "…", "url": "…", "hours": 20, "price_usd": 0, "free": true}],
     "certs": [{"name": "CKA", "issuer": "CNCF", "required": false, "url": "…"}]}
  ],
  "excess": [{"skill": "…"}],
  "certs_required": [{"name": "…", "issuer": "…", "held": false, "evidence": "…"}],
  "certs_missing": ["…"],
  "learning_plan": [{"step": 1, "skill": "kubernetes", "prereqs": ["docker"], "est_hours": 25, "free": true}],
  "tips": ["…"],
  "fit_summary": "…the manager's plain-language read…",
  "low_confidence": false,
  "failed_checks": [],
  "models": {"manager": "MiniMax-M3.1-Flash", "worker": "deepseek-v4-pro"},
  "created_at": "…"
}
```

Contract rules:
- `score` is computed by code. `factors` always explains it.
- `factors` carries the four scored components plus the two raw deltas `experience_fit` was derived
  from (`experience_delta`, `seniority_delta`) — see `docs/PLAN.md` §5.
- every entry in `missing` has `jd_evidence` — a gap without evidence fails the gate.
- `missing[].courses` may be empty when the catalogue has no entry; the gap is still reported.
- `low_confidence: true` means the self-check gate did not pass. `failed_checks` says which.

---

## 5. Status codes used

| Code | When |
|---|---|
| 200 | read succeeded |
| 202 | job accepted and queued |
| 400 | malformed request |
| 404 | unknown id, or it belongs to another session |
| 409 | wrong state (result requested while running, session already deleting) |
| 413 | upload too large, JD text too long |
| 415 | unsupported file type |
| 422 | validation failed (missing `jd_text` and `jd_document_id`) |
| 429 | rate limited |
| 500 | unexpected — the response body still uses the error envelope, never a stack trace |
