# T-022 · Chunking + the pgvector store (embeddings off until a provider exists)

- status: done
- quest: Q2
- depends: T-003, T-021
- owner: s-20261109-1100
- updated: 2026-11-10 00:20
- files: apps/ai/app/retrieval/**, apps/ai/alembic/**, apps/ai/tests/retrieval/**, apps/ai/app/core/config.py

## Goal

The machinery for retrieval, built and proven **without embedding anything**: chunk the parsed text
with its source metadata, store the chunks in Postgres with an `embedding` column that stays
**NULL**, and prove the store works with the pgvector rules that will matter the day a provider
exists.

## Context you need

- The table is `chunks` in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2 — `id`, `job_id`,
  `document_id`, `ordinal`, `content`, `meta`, and `embedding halfvec(N) null`.
- **The chunker works on LangChain `Document`s** — the same type T-021's parsers return
  (`langchain_core.documents.Document`, already pinned in `langchain-core`). It consumes them and
  produces them, so the chain (T-024) receives the same shape the parser emitted.
- **Embeddings are OFF in v1** (`AD-007b`): neither MiniMax nor DeepSeek serves embeddings on the
  APIs we use. `AI_EMBEDDING_*` is empty in `.env.example` and **nothing may be embedded**. You are
  building the machinery and the schema, not the vectors.
- The pgvector rules are in [`docs/research/04-pgvector.md`](../research/04-pgvector.md) — the
  **zero-vector trap**, the **iterative scan** (we filter by `job_id` on every query), the
  **halfvec** operator class, and "**build the index after bulk loading**".
- The ai service has its **own** Alembic project (`alembic_version_ai`) — see `AD-012`.

## Done when

- [x] `docker compose exec ai pytest -q` → `49 passed, 2 skipped` (the two live provider tests)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] `alembic upgrade head` → `0002`; `current` → `0002 (head)` in `alembic_version_ai`; `downgrade base` + `upgrade head` both work
- [x] `\d chunks` → `id, job_id, document_id, ordinal, content, meta, embedding halfvec(1536)`; `embedding` is **nullable**
- [x] **no vectors were written**: a test asserts `count(embedding IS NOT NULL) = 0`; nothing called an embedding provider
- [x] chunking prefers paragraph boundaries, respects the size limit, and the concatenation of chunks equals the parsed text (overlap 0)
- [x] each chunk's `meta` keeps `source`, `mime`, `page`, `section`, `char_start`, `char_end`; slicing the parsed text by the offsets equals the chunk
- [x] deterministic: two runs produce identical contents, metadata and order (test)
- [x] the store reads back a known phrase with its metadata intact (`source`, `page`, `section`, `chunk_id`, `ordinal`)
- [x] whitespace-only input → zero chunks, no error (test)
- [x] limits live in config: `CHUNK_MAX_CHARS` (1200) and `CHUNK_OVERLAP_CHARS` (0)
- [x] **no HNSW index** was created; the report states the index lands with the first real embeddings (`CREATE INDEX CONCURRENTLY` in production)
- [x] the vector path is **one function** — `vector_search()` in `apps/ai/app/retrieval/store.py` (see report)

## Files you may touch

- `apps/ai/app/retrieval/**` (the chunker, the store, the search)
- `apps/ai/alembic/**` (the `chunks` revision)
- `apps/ai/tests/retrieval/**`
- `apps/ai/app/core/config.py` (the chunking limits)

## Do not touch

- `apps/api/**` — the API service never touches the `chunks` table.
- `apps/ai/app/llm/**` (T-020), `apps/ai/app/parsers/**` (T-021).
- `docs/research/04-pgvector.md` — it is the input to this task.
- The pinned dependency versions — if you need `pgvector` as a Python package, say so in the report
  (it is **not** pinned yet).

## Notes / gotchas

- **A NULL embedding is not indexed.** Under cosine distance a zero vector is not in the HNSW graph
  either — so a row with `embedding IS NULL` must never be a candidate for a vector search. With
  embeddings off, the search is **keyword/alias only** — that is the point of this task.
- **We filter by `job_id` on every query.** With `hnsw.ef_search = 40` and a selective filter the
  planner returns far fewer rows than expected — the fix is
  `SET hnsw.iterative_scan = strict_order`. Write that into the query path now, even though the
  vector path is off, so it is not forgotten when embeddings arrive.
- **The `halfvec` operator class is `halfvec_cosine_ops`**, not `vector_cosine_ops`, and one index
  serves one distance function.
- **Build the index after the bulk load**, never before.
- **Do not create the HNSW index now.** An index over an all-NULL column is dead weight and a
  false promise. The report must say plainly that the index lands with the first real embeddings.
- The chunk text is **user content**: it goes into the `content` column and nowhere else — not into
  a log line, not into an event payload, not into an exception message.
- **A committed migration is frozen** — `apps/ai/alembic/versions/0001_llm_calls.py` is applied;
  your new column/table goes in a **new** revision.

## Research notes

- **The `halfvec(1536)` column needs no `pgvector` Python package.** The column is always NULL
  today, so `app/retrieval/models.py` (and the migration) declare a tiny `UserDefinedType` whose
  `get_col_spec()` returns `halfvec(1536)`. When embeddings arrive, either keep it or add the
  package then.
- **Chunk spans are contiguous slices** of each page's text. The splitter prefers `\n\n`, then
  `. `/`!\n`/`?\n`, then a space, then a hard cut; with the default `overlap=0`, joining the chunks
  reproduces the parsed text **exactly**. Overlap > 0 intentionally duplicates the overlap region
  (the reconstruction test uses 0).
- **Whitespace-only slices are dropped**; the reconstruction guarantee is therefore "modulo
  whitespace-only slices", which is the only place text can be lost. Documented in the chunker.
- **`section` is the nearest preceding heading-looking line** (2–80 chars, no trailing punctuation,
  ≥80 % uppercase) — a resume heuristic, not NLP. It is present on every chunk (`""` when none).
- **Offsets are global**: `doc.metadata.char_start + local_start`, so they index the parser's
  assembled text.
- **The vector path is exactly `vector_search()`** in `app/retrieval/store.py`. It already excludes
  `embedding IS NULL`, sets `hnsw.iterative_scan = strict_order` before a filtered query, and uses
  the planner-friendly bare `ORDER BY embedding <=> CAST(:embedding AS halfvec)` form. It raises
  `EmbeddingsNotConfigured` while `AI_EMBEDDING_MODEL` is empty (AD-007b). When a provider exists,
  only that function's provider call/embedding literal changes.
- **No HNSW index is created.** Over an all-NULL column it is dead weight; the index will be built
  with the first real embeddings (`CREATE INDEX CONCURRENTLY` in production, after the bulk load,
  `halfvec_cosine_ops`).
- **One extra constraint** beyond DATA_MODEL: `uq_chunks_job_document_ordinal` makes duplicate
  ordinals impossible and keeps re-runs honest. It is not an index on the vector column.
- The model lives in `app/retrieval/models.py` (not `app/db/models.py`) because this task owns
  `retrieval/**`; it subclasses the same `Base`.

## Work log

- 2026-11-09 s-20261109-1100: claimed; added the `chunks` model/migration, the deterministic
  paragraph-aware chunker, the keyword store/search and the single vector-path function; added 15
  tests; verified the migration and the psql shape.

## Report

### 2026-11-09 · worker s-20261109-1100

- changed:
  - `apps/ai/app/retrieval/models.py` (new) — `Chunk` + custom `HalfVector(1536)` type.
  - `apps/ai/app/retrieval/chunking.py` (new) — `ChunkSettings`, `chunk_documents`, deterministic span splitter.
  - `apps/ai/app/retrieval/store.py` (new) — `store_chunks`, `search_chunks`, `vector_search`, `EmbeddingsNotConfigured`.
  - `apps/ai/app/retrieval/__init__.py` (new) — exports.
  - `apps/ai/alembic/versions/0002_chunks.py` (new) — the `chunks` table, `ix_chunks_job_id`, unique ordinal constraint; **no HNSW**.
  - `apps/ai/app/core/config.py` — `chunk_max_chars`, `chunk_overlap_chars`.
  - `apps/ai/tests/retrieval/{conftest,test_chunking,test_store}.py` (new) — 15 tests.
- verified:
  - `pytest -q tests/retrieval` → `15 passed`; full suite → `49 passed, 2 skipped`.
  - `ruff check .` → clean; `ruff format --check .` → `38 files already formatted`.
  - `alembic upgrade head` → `0002`; `current` → `0002 (head)`; `downgrade base` + `upgrade head` both succeed.
  - `\d chunks` → the seven documented columns; `embedding halfvec(1536)` nullable; no HNSW index.
  - tests prove: exact reconstruction, size limit, paragraph preference, metadata/offset honesty, determinism, whitespace-only → no chunks, ordered NULL embeddings, keyword read-back with metadata, job scoping, `vector_search` refusal.
- issues:
  - The vector path is dormant by design; the HNSW index is intentionally absent until the first
    real embeddings.
  - `section` is a heuristic heading, not a structural parse; DOCX tables are still outside.
- next: T-024/T-025 can call `chunk_documents` + `store_chunks`; T-023 owns the queue.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-10 · manager s-20261110-0020
- verdict: **accepted**
- checked: the worker's suite **plus an independent probe** the manager wrote and ran inside the ai
  container (**22 checks, 0 failures**).
  - `pytest -q tests/retrieval` → `15 passed`; the full ai suite → `49 passed, 2 skipped`. `ruff check
    .` → `All checks passed!`; `ruff format --check .` → `38 files already formatted`.
  - `alembic current` → `0002 (head)`, in the **`alembic_version_ai`** table (`AD-012`).
  - `\d chunks` → **exactly the seven documented columns**, `embedding halfvec(1536)` **nullable**, and
    the indexes are `chunks_pkey`, `ix_chunks_job_id` and the unique
    `uq_chunks_job_document_ordinal` — **no HNSW index**, exactly as the brief required.
  - **The reconstruction is exact**: joining the chunk contents reproduces each page's text
    character for character (73/73 and 41/41) — no text lost, none duplicated.
  - **The offsets are global and honest**: `parsed_text[char_start:char_end] == page_content` for
    **every** chunk, and the offsets index the *parser's* assembled text (the manager checked the
    slice equality against `ParseResult.text`, not against the chunk list).
  - **Determinism**: the same input gives the same chunks, with the same offsets.
  - **Every stored embedding is NULL** ✓ and the ordinals are `0..n-1` ✓.
  - **The keyword search** finds a phrase that is really in the document, the hit carries its
    metadata (`page`, `ordinal`, `chunk_id`, the offsets…), a phrase that is **not** in the document
    finds nothing, and **another job's chunks are not visible** (the search is job-scoped).
  - **`vector_search` refuses** with `EmbeddingsNotConfigured` while the provider is absent — and it
    already carries the pgvector rules for the day it is not: `SET LOCAL hnsw.iterative_scan =
    strict_order`, `embedding IS NOT NULL`, and the planner-friendly bare
    `ORDER BY embedding <=> CAST(:embedding AS halfvec)`.
- notes:
  - **The section heuristic is a heuristic, and it behaves.** The manager checked it at three chunk
    sizes: the first chunk of a page has `section=""` (nothing precedes it) and the next chunk picks
    up `EXPERIENCE` / `SKILLS` — a resume heuristic, not a structural parse, exactly as documented.
  - **`halfvec(1536)` needs no `pgvector` Python package** — the column is declared with a tiny
    `UserDefinedType` that renders `halfvec(1536)`. The column is always NULL today, so the package
    would be dead weight; the worker left the door open for when a provider exists.
  - **One trap worth recording (the manager's note):** the dimension is **fixed by the migration**
    at 1536, and `AI_EMBEDDING_DIM` in `.env.example` also says 1536. They agree today, but a
    **committed migration is frozen** — changing the env var alone would make the code and the
    column disagree. Changing the dimension needs a **new** revision. Filed in the backlog.
  - **The one-row-per-chunk unique constraint** (`uq_chunks_job_document_ordinal`) is beyond
    `DATA_MODEL.md` — a good addition: duplicate ordinals are impossible and a re-run is honest.
  - **Noted, not a defect:** whitespace-only slices are dropped, so the reconstruction guarantee is
    "exactly, modulo whitespace-only slices" — the worker says so in the chunker's docstring.
- next: **T-024/T-025** (the two chains) can call `chunk_documents()` + `store_chunks()`. **T-023**
  (the queue and the worker) owns the job loop that will call them.
