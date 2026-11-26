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

### Status (the diagnostic page)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/v1/status` | public | the state of every service in the stack — **states only** |

```json
{ "api": "ok", "db": "ok", "redis": "ok", "ai": "ok" }
```

Rules, and they are not negotiable:

- **States only.** The value of each key is `ok` \| `down` \| `unknown`. The response must **never**
  contain a URL, a DSN, a hostname, a port or a credential — not `postgresql+asyncpg://…`, not
  `redis://…`, not `http://ai:8001`, not `localhost:5432`. The browser must not be able to learn
  the internal topology.
- **It returns `200` even when a dependency is down** (that is the whole point of the page) — the
  client renders the states. Only a failure of the api service itself makes the request fail.
- **No session and no user data.** It is public: it must answer when the api is up but the
  database is not, and it must never touch a session.
- Cheap: no heavy queries, no locks, no waiting on a slow dependency beyond a short timeout.

### Session

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/session` | public | create a session (normally created implicitly by the first upload) → `{id, created_at, delete_after}` |
| GET | `/api/v1/session` | cookie | current session state → `{id, created_at, last_seen_at, delete_after, status, document_count}` |
| POST | `/api/v1/session/extend` | cookie | slide `delete_after` forward (the "keep alive" button) |
| POST | `/api/v1/session/heartbeat` | cookie | **the liveness ping** — slide the *idle* deadline forward. No body |
| POST | `/api/v1/session/end` | cookie | **the browser beacon** — same effect as `DELETE /session`, but POST so `navigator.sendBeacon` can call it |
| DELETE | `/api/v1/session` | cookie | **delete everything now** → `{deleted: true, documents_deleted: n}` |

> `DELETE /session` is idempotent. A second call returns `{deleted: true, documents_deleted: 0}`.
>
> **The beacon endpoint.** `navigator.sendBeacon` can only **POST**, so the browser's `pagehide`
> beacon calls `POST /api/v1/session/end`. It takes **no body, no CSRF token and no content type**,
> and it does exactly what `DELETE /api/v1/session` does. It is safe against a cross-site request:
> the session cookie is `SameSite=Lax`, so the browser does not attach it to a cross-site POST — and
> a request without the cookie deletes nothing.
>
> **The heartbeat.** A tiny POST that says "this session is still in use" — it slides the **idle**
> deadline (`delete_after`) forward and never touches the hard ceiling. It is the only thing that
> keeps a session alive, so a tab that is open but idle stops sending it and the session is swept.
> It **never creates a session**: no cookie → `404` `invalid_session`.

### The session's two clocks

A session ends when **either** deadline passes:

| Field | What it is | Who moves it |
|---|---|---|
| `delete_after` | the **idle deadline** — when the session dies if nobody touches it | the heartbeat |
| `hard_expires_at` | the **hard ceiling** — the absolute lifetime, set when the session is created | **nobody** |

Both are returned by `GET /api/v1/session`:

```json
{ "id": "…", "created_at": "…", "last_seen_at": "…", "delete_after": "…",
  "hard_expires_at": "…", "status": "active", "document_count": 0 }
```

`POST /api/v1/session/heartbeat` returns the same shape **without `document_count`** — it is cheap
on purpose: it must not count the documents, and it must not write an audit row.

```json
{ "id": "…", "created_at": "…", "last_seen_at": "…", "delete_after": "…",
  "hard_expires_at": "…", "status": "active" }
```

The janitor sweeps a session when `delete_after <= now` **or** `hard_expires_at <= now`. The
heartbeat extends the idle deadline only — a session that is in use still reaches its ceiling.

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
| GET | `/api/v1/jobs` | cookie | the session's analyses, **newest first**: `list[JobSummary]` = `{id, status, step, progress_pct, score?, band?, error?, created_at}` — the list the report page shows (T-040, T-046) |
| GET | `/api/v1/jobs/{id}` | cookie | `{id, status, step, progress_pct, error?, document_id?, created_at, finished_at}` — `document_id` is the resume the analysis used, so "New JD" can re-analyse it (T-046) |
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
| POST | `/internal/sessions/{id}/purge` | **delete every row and artefact of a session** → `{rows_deleted: n, files_deleted: n}`; idempotent, unknown session → zeros |
| GET | `/internal/sessions/{id}/usage` | the audit totals for a session → `{job_count, tokens_used, cost_usd}` |
| POST | `/internal/sessions/{id}/running` | is any job of the session `queued` or `running`? → `{running: bool}` |
| GET | `/internal/sessions/{id}/jobs` | the session's jobs, newest first → `[{id, status, step, progress_pct, created_at}]` |
| GET | `/internal/jobs/{id}/stream` | the SSE frames the api proxies to the browser (T-029) |
| GET | `/admin/usage?days=7` | spend, tokens, latency and failures per model/role/step |
| GET | `/admin/jobs/{id}` | the full run: every task, report, verification, decision, artefact, model call |
| POST | `/admin/jobs/{id}/replay` | re-run the same input with a different model or prompt version → a second job; the two reports can be diffed |
| GET | `/admin/health` | provider reachability, rate-limit status, queue depth |

### The internal session endpoints (T-028)

The api calls these **without a session cookie** — the id in the path is the credential, and the
service is never exposed to the browser. They return counts/totals only, never document text.

```jsonc
// POST /internal/sessions/{id}/purge
{ "rows_deleted": 8, "files_deleted": 2 }   // idempotent; unknown session -> both 0

// GET /internal/sessions/{id}/usage
{ "job_count": 1, "tokens_used": 15, "cost_usd": "0.250000" }

// POST /internal/sessions/{id}/running
{ "running": true }                          // queued or running; done/failed/cancelled -> false

// GET /internal/sessions/{id}/jobs
// the session's analyses, newest first (the api's list source)
[ { "id": "…", "document_id": "…", "status": "done", "step": "done", "progress_pct": 100,
    "score": 85.0, "band": "strong", "error": null, "created_at": "…" } ]
// `document_id` is the resume the analysis used and `error` is the fixed, user-safe sentence of a
// failed run - the api passes both on to the browser's list (T-046).
```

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
  "seniority_note": null,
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
  "unmapped": [
    {"side": "profile", "text": "Underwater Origami", "evidence": "…the document's own span…"},
    {"side": "requirement", "text": "Quantum Basket Weaving", "evidence": "…the JD's own span…"}
  ],
  "certs_required": [{"name": "…", "issuer": "…", "held": false, "evidence": "…"}],
  "certs_missing": ["…"],
  "learning_plan": [{"step": 1, "skill": "kubernetes", "prereqs": ["docker"], "est_hours": 25, "free": true}],
  "tips": ["…"],
  "fit_summary": "…the manager's plain-language read…",
  "warnings": ["Excluded 'Application Developer' from skills: its claim is not supported by the quote it cited."],
  "catalogue_rows": 350,
  "low_confidence": false,
  "failed_checks": [],
  "models": {"manager": "MiniMax-M3.1-Flash", "worker": "deepseek-v4-pro"},
  "created_at": "…"
}
```

Contract rules:
- `score` is computed by code. `factors` always explains it.
- `factors` carries the four scored components plus the two raw deltas `experience_fit` was derived
  from (`experience_delta`, `seniority_delta`) — see `docs/PLAN.md` §5. When the candidate's level
  could not be read, the payload's copy of `factors` also carries `seniority_unread: true`. It is a
  note about an absent input, **not** a seventh scored factor: the six factors and the arithmetic
  are unchanged, and `seniority_delta` is then the resolved worst case (+1), not a reading of the
  candidate (T-079/T-080).
- `seniority_note` is `null` when a level was read. When it was not, it carries the one sentence the
  page and the Markdown download quote verbatim: *"We could not read your title, so the score does
  not give you the benefit of the doubt."* (T-080).
- every entry in `missing` has `jd_evidence` — a gap without evidence fails the gate.
- `missing[].courses` may be empty when the catalogue has no entry; the gap is still reported.
- `low_confidence: true` means the self-check gate did not pass. `failed_checks` says which.
- `unmapped` is the fourth bucket (T-031, surfaced by T-048): free text the **catalogue** could not
  resolve, `side: "profile"` (a skill in the resume) or `side: "requirement"` (a line in the JD).
  It is **never** a gap, never an `excess` entry, and never in the score's denominator — it is a
  question about our catalogue, and the report says so. `evidence` is the document's own span.
- `warnings` are the claims a chain could not evidence (T-047/T-050): an item it dropped is listed
  here (`Excluded '…' from skills|roles|education|certifications|job requirements|job
  certifications: …`) instead of vanishing, plus `document_truncated:<n>` when the input was cut.
  Since T-063 the cut also names its **unit** — one `document_unread:…` line per kind of drop: the
  tail of a named section, or the whole sections that were left out (with their labels) — so a user
  can see whether the skills section was among them. The page renders them as "what we could not
  place".
- `judgements` (T-066) are the spans a deterministic rule could not read, each with the model's
  verdict: `{skill, strength, trigger, doc_evidence}` where `strength` is `evidenced` (the sentence
  says the person did, built, shipped or maintained it), `mentioned` (it only names it — a meetup, an
  interest, a plan) or `negated` (the sentence denies it, and the claim is **excluded and named** in
  `warnings` instead). `trigger` says which rule made it ambiguous (`negation`, `employer`, `title`).
  A row without a judgement is simply a row — the key holds only the judged ones.
- `catalogue_rows` is how many skills the catalogue holds for this run, so the page can say
  "outside our catalogue of 350 skills" without hard-coding it.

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
