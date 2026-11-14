# DATA_MODEL

One PostgreSQL database: `gapfinder`. Two schemas' worth of tables, but **one owner per table** — the
API never reads the AI service's tables, and the AI service never reads the API's tables.

| Service | Owns |
|---|---|
| `apps/api` | `sessions`, `documents`, `session_audit` |
| `apps/ai` | `jobs`, `job_events`, `tasks`, `task_reports`, `task_verifications`, `decisions`, `chunks`, `analyses`, `llm_calls`, `skill_catalog` |

**Deletion rule:** every user-scoped table has `session_id`, so "the user left" is one
`DELETE ... WHERE session_id = ?` per table — transactional, and therefore testable.

---

## 1. API-owned tables

### `sessions`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | random identifier. It is **not** the cookie value — it is what `documents.session_id` and the AI service's `jobs.session_id` point at |
| `token_hash` | `text` not null, unique | **sha256 of the cookie token.** The plaintext token exists only in the cookie |
| `owner_id` | `uuid` null | future accounts. Null in v1. |
| `created_at` | `timestamptz` | |
| `last_seen_at` | `timestamptz` | sliding activity — moved by the heartbeat |
| `closed_at` | `timestamptz` null | set by the `pagehide` beacon or "End session" |
| `delete_after` | `timestamptz` | the **idle deadline** — `last_seen_at + SESSION_TTL_SECONDS`. Moved by the heartbeat |
| `hard_expires_at` | `timestamptz` | the **hard ceiling** — set at creation (`created_at + SESSION_MAX_SECONDS`) and **never moved**. The absolute lifetime of the session |
| `status` | `active` \| `deleting` \| `deleted` | `deleting` makes the purge resumable |
| `deleted_at` | `timestamptz` null | |

Indexes: `token_hash` (unique — the cookie lookup), `delete_after` (janitor sweep), `hard_expires_at`
(janitor sweep), `status`.

> **Two clocks** (`AD-014`): a session ends when `delete_after <= now` (nobody is using it) **or**
> `hard_expires_at <= now` (it has been alive too long, whatever the user is doing). The heartbeat
> moves the first and never the second.
>
> **Token handling:** the cookie carries a random 256-bit value; the row stores only its SHA-256
> hash in `token_hash`. A database leak must not yield live sessions. The `id` column is a separate
> random uuid — it is an identifier, not a secret, and it is what the rest of the system joins on.
> See `AD-010` in [`DECISIONS.md`](DECISIONS.md).

### `documents`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `session_id` | `uuid` fk → `sessions` | cascade on delete |
| `kind` | `resume` \| `jd` \| `doc` | |
| `filename` | `text` | original name, sanitised (display only) |
| `mime` | `text` | **sniffed**, not taken from the upload header |
| `size_bytes` | `int` | |
| `sha256` | `text` | dedupe + integrity |
| `stored_path` | `text` | `data/uploads/{session_id}/{uuid}.{ext}` — server-built only |
| `created_at` | `timestamptz` | |

Indexes: `session_id`, `sha256`.

### `session_audit`

PII-free. Never deleted automatically.

| Column | Type | Notes |
|---|---|---|
| `session_id_hash` | `text` pk | sha256 of `sessions.id` — the audit row cannot be joined back to a live session |
| `created_at` | `timestamptz` | |
| `deleted_at` | `timestamptz` | |
| `document_count` | `int` | |
| `total_bytes` | `int` | |
| `job_count` | `int` | |
| `tokens_used` | `int` | summed from `llm_calls` |
| `cost_usd` | `numeric(10,4)` | summed from `llm_calls` |
| `duration_ms` | `int` | |

---

## 2. AI-owned tables

### `jobs`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | also the Redis queue payload |
| `session_id` | `uuid` | for the purge — not an FK (the AI service must not depend on the API's tables) |
| `document_id` | `uuid` | the resume / document |
| `jd_document_id` | `uuid` null | when the JD was uploaded; null when pasted |
| `jd_text` | `text` null | the **pasted** JD. Added in `0003`: the worker needs it and the queue payload stays only the job id |
| `status` | `queued` \| `running` \| `done` \| `failed` \| `cancelled` | |
| `step` | `text` | current step label, for the progress bar |
| `progress_pct` | `int` | 0–100 |
| `error` | `text` null | user-safe message; the detail lives in `job_events` |
| `model_manager` | `text` | which model ran the manager |
| `model_worker` | `text` | which model ran the worker |
| `prompt_versions` | `jsonb` | `{profile: "p3", requirements: "p2", …}` |
| `attempt` | `int` | how many times the worker has started it. Added in `0003` |
| `lease_until` | `timestamptz` null | the crash-safe lease. Added in `0003`: a `running` job whose lease expired is requeued once, then failed |
| `created_at` / `finished_at` | `timestamptz` | |

Indexes: `session_id`, `status`, `created_at`.

### `job_events`

Append-only. The runtime's ledger.

| Column | Type | Notes |
|---|---|---|
| `id` | `bigserial` pk | |
| `job_id` | `uuid` | |
| `seq` | `int` | monotonic per job — the SSE cursor |
| `step` | `text` | |
| `status` | `text` | `started` \| `ok` \| `failed` \| `info` |
| `message` | `text` | **user-safe text only — never file contents** |
| `payload` | `jsonb` | structured extras (counts, ids) — never user content |
| `created_at` | `timestamptz` | |

Index: `(job_id, seq)`.

### `tasks` — the runtime manager's task list

Same vocabulary as the dev workflow's task files.

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `job_id` | `uuid` | |
| `seq` | `int` | `t01`, `t02`, … in creation order |
| `title` | `text` | |
| `status` | `ready` \| `in-progress` \| `review` \| `done` \| `blocked` \| `escalated` | |
| `role` | `manager` \| `worker` | who executes it |
| `objective` | `text` | the brief's goal |
| `brief` | `jsonb` | the full brief: inputs, output path, schema, acceptance criteria, allowed tools, budget |
| `acceptance` | `jsonb` | list of criteria — **must not be empty** |
| `allowed_tools` | `text[]` | enforced by the tool layer, not by prompt |
| `max_tool_calls` / `max_model_calls` | `int` | budget |
| `attempt` | `int` | 1, 2, … a retry is a new task row pointing at the same logical step |
| `parent_task_id` | `uuid` null | the task this one revises/replaces |
| `created_at` / `started_at` / `finished_at` | `timestamptz` | |

### `task_reports` — what the worker produced

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `task_id` | `uuid` | |
| `status` | `done` \| `failed` | |
| `summary` | `text` | |
| `findings` | `jsonb` | list of strings |
| `claims` | `jsonb` | `[{text, evidence: [{artifact, span}]}]` — every claim cites evidence |
| `artifacts` | `jsonb` | `[{kind, path, sha256}]` |
| `self_check` | `jsonb` | the worker's own checks — **self-reported, not trusted** |
| `error` | `jsonb` null | `{class, message, at_step, retryable}` |
| `diagnosis` | `jsonb` null | `{root_cause, evidence, suggested_fix, suggested_next_action}` |
| `created_at` | `timestamptz` | |

### `task_verifications` — the manager's verdict

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `task_id` | `uuid` | |
| `decision` | `accept` \| `revise` \| `reassign` \| `retry` \| `split` \| `escalate` \| `skip` | |
| `checks` | `jsonb` | the deterministic gate results: `{schema: pass, evidence: fail, …}` |
| `rationale` | `text` | why |
| `confidence` | `float` | 0–1 |
| `created_at` | `timestamptz` | |

### `decisions` — the manager's decision log

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `job_id` | `uuid` | |
| `task_id` | `uuid` null | |
| `decision` | `text` | same vocabulary as above |
| `rationale` | `text` | |
| `next_task` | `jsonb` null | the brief that was created as a result |
| `created_at` | `timestamptz` | |

### `chunks` — embeddings for retrieval

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `job_id` | `uuid` | |
| `document_id` | `uuid` | |
| `ordinal` | `int` | |
| `content` | `text` | the chunk text |
| `meta` | `jsonb` | page, section, char offsets |
| `embedding` | `halfvec(N)` null | **null while embeddings are off** |

Index (created in Q3): `hnsw (embedding halfvec_cosine_ops)`.

> **pgvector rules that matter here** (`docs/research/04-pgvector.md`): normalise embeddings before
> insert — under cosine distance a zero vector is not indexed; set
> `hnsw.iterative_scan = strict_order` when filtering by job; build the index after bulk load.

### `analyses` — the report

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` pk | |
| `job_id` | `uuid` | |
| `score` | `float` | computed in code |
| `band` | `text` | `strong` \| `moderate` \| `weak` |
| `factors` | `jsonb` | the components behind the score |
| `matched` / `missing` / `excess` | `jsonb` | skill lists with evidence |
| `certs_required` / `certs_missing` | `jsonb` | with `required: true|false` and a source |
| `learning_plan` | `jsonb` | per gap: courses, order, hours, cost, provider |
| `tips` | `jsonb` | resume tips |
| `fit_summary` | `text` | the narrative the manager wrote |
| `low_confidence` | `bool` | the gate did not pass |
| `failed_checks` | `jsonb` | which checks failed |
| `payload` | `jsonb` | the whole report as returned by the API |
| `created_at` | `timestamptz` | |

### `llm_calls` — the usage ledger

| Column | Type | Notes |
|---|---|---|
| `id` | `bigserial` pk | |
| `job_id` | `uuid` | |
| `task_id` | `uuid` null | |
| `step` | `text` | `extract_profile`, `match`, `critic`, … |
| `role` | `manager` \| `worker` \| `judge` | |
| `provider` | `text` | `minimax` \| `deepseek` |
| `model` | `text` | |
| `input_tokens` / `output_tokens` | `int` | |
| `cost_usd` | `numeric(10,6)` | 0 when the price table has no entry |
| `latency_ms` | `int` | |
| `ok` | `bool` | |
| `error` | `text` null | |
| `created_at` | `timestamptz` | |

Indexes: `job_id`, `created_at`, `(role, model)`.

> This table is also the **credits ledger** for the future login phase — a credit is a debit against
> these rows. It is written from day one for exactly that reason.

### `skill_catalog` — skills, courses, certifications

| Column | Type | Notes |
|---|---|---|
| `skill` | `text` pk | canonical name (`postgresql`) |
| `display_name` | `text` | `PostgreSQL` |
| `aliases` | `text[]` | `postgres`, `psql`, `postgre sql` |
| `category` | `text` | `backend`, `data`, `cloud`, … |
| `importance` | `float` | 0–1 — orders the report's gaps (`docs/API.md` §4 shows it per gap). It is **not** part of the score's arithmetic: `docs/PLAN.md` §5 weights coverage, nice-to-haves, experience and the certificate gate only |
| `certs` | `jsonb` | `[{name, issuer, required_hint, url, validity_months}]` |
| `courses` | `jsonb` | `[{name, provider, url, hours, price_usd, free, level}]` |
| `prereqs` | `text[]` | for the learning-plan ordering |
| `source` | `varchar(16)` | `catalog` \| `agent` — an agent-extended row is flagged for review |
| `updated_at` | `timestamptz` | |

Seeded from `scripts/seed_catalog.py` (~350 skills, software engineering + data/analytics).

---

## 3. Migrations

- **Alembic**, one revision per change, committed to git.
- **One database, two Alembic projects** — `apps/api/alembic` and `apps/ai/alembic`. Each service owns
  its own table set, so each owns its own migration tree.
- **The two trees must not share a version table.** The api project uses the default
  `alembic_version`; the ai project uses **`alembic_version_ai`** (`version_table` in
  `apps/ai/alembic/env.py`). With one shared table the ai tree would read the api's revision, decide
  its own migration was already applied, and skip it — and the two services would fight over one
  row. See `AD-012` in [`DECISIONS.md`](DECISIONS.md).
- In dev, apply them explicitly:
  `docker compose exec api alembic upgrade head` and `docker compose exec ai alembic upgrade head`.
  In production migrations are a **release step** (T-045), not something a container does on boot.
- The `vector` extension is created by `infra/postgres/init.sql` on first boot of the volume.

## 4. Retention

| Data | Lifetime |
|---|---|
| Sessions, documents, jobs, events, tasks, reports, chunks, analyses | until the session ends |
| `llm_calls` | until the session ends (the audit row keeps the totals) |
| `session_audit` | forever (no PII) |
| Uploaded files, artefacts, `report.md`, `run.md` | until the session ends |
| Catalogue | forever |

## 5. What is deliberately **not** stored

- No email, phone, IP address or User-Agent. (The privacy promise is stronger than "we don't log
  it" — we don't have the column.)
- No user content in logs, events, task reports or `payload` columns beyond what the report needs.
- The `PII` middleware redacts identifiers before the text reaches a provider; the redacted form is
  what gets embedded, matched and stored.
