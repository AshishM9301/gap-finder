# T-022 · Chunking + the pgvector store (embeddings off until a provider exists)

- status: ready
- quest: Q2
- depends: T-003, T-021
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `docker compose exec ai alembic upgrade head && docker compose exec ai alembic current` → the
      new revision applied, in the **`alembic_version_ai`** table; and
      `alembic downgrade base && alembic upgrade head` → both directions work
- [ ] `docker compose exec postgres psql -U gapfinder -d gapfinder -c "\d chunks"` → the table has
      the columns of `DATA_MODEL.md` §2, and `embedding` is **nullable**
- [ ] **the chunks table is empty of vectors**: a test asserts every stored `embedding` is **NULL**,
      and the report states that nothing was embedded
- [ ] chunking splits the parsed text on **paragraph boundaries** where possible, keeps the chunks
      within a size limit, and **never loses or duplicates text** (a test asserts the
      concatenation of the chunks equals the parsed text, modulo the whitespace the chunker documents)
- [ ] each chunk keeps its **source metadata** in `meta`: the page number, the section and the
      character offsets it came from — so a claim can be pointed back at the document
- [ ] the chunks are **deterministic**: the same parsed text produces the same chunks, with the same
      ordinals and the same hashes, every time (a test runs it twice)
- [ ] the store **reads back** what it wrote: a search for a known phrase finds the chunk that
      contains it, with its metadata intact
- [ ] a **zero-length or whitespace-only** parse produces **no** chunks and no error
- [ ] the chunking limits (size, overlap) live in the **config**, not hard-coded
- [ ] **no HNSW index is created on the embedding column** while the column is always NULL — a
      half-built index over NULLs is worse than none. The report states the index will be built
      with the first real embeddings (`CREATE INDEX CONCURRENTLY` in production)
- [ ] the retrieval code is **written so the vector path is one function**: when a provider appears,
      only that function changes — say in the report exactly which one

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
