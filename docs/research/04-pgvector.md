# 04 — pgvector (vector search inside our Postgres)

**Question.** How do we store and search embeddings in the Postgres we already run, and what are the
traps?

**Answer.**

### The extension

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Docker image: `pgvector/pgvector:pg17` (Postgres 17 + pgvector 0.8.7). Created automatically by
`infra/postgres/init.sql` on first boot.

### Types

| Type | Max dims | Storage | When |
|---|---|---|---|
| `vector` | 2,000 | `4 * dims + 8` bytes | full precision |
| **`halfvec`** | **4,000** | `2 * dims + 8` bytes | **our choice** — half the memory, plenty accurate |
| `bit` | 64,000 | 1 bit/dim | binary quantisation |
| `sparsevec` | 1,000 non-zeros | | sparse vectors |

### Distance operators

| Operator | Metric |
|---|---|
| `<->` | L2 |
| `<#>` | negative inner product |
| `<=>` | **cosine** (ours) |
| `<+>` | L1 |
| `<~>` / `<%>` | Hamming / Jaccard |

### The index

```sql
CREATE INDEX ON chunks USING hnsw (embedding halfvec_cosine_ops);
```

HNSW beats IVFFlat on the speed/recall trade-off; IVFFlat builds faster and uses less memory. HNSW
tunables: `m` (16), `ef_construction` (64), and `hnsw.ef_search` (40) at query time.

**Build the index after bulk loading**, and use `CREATE INDEX CONCURRENTLY` in production.

### The traps that will bite us

1. **Zero vectors are not indexed under cosine distance.** Normalise every embedding before insert.
   A `NULL` embedding is also not indexed.
2. **Filtering happens *after* the index scan.** With `ef_search = 40` and a filter that matches
   10 % of rows, you get ~4 rows instead of 10. Fix with
   `SET hnsw.iterative_scan = strict_order;` — we filter by `job_id` on every query, so this is
   mandatory for us.
3. **The planner will not use the index** unless the query is `ORDER BY embedding <=> $1 LIMIT k`
   with a bare distance expression. `ORDER BY 1 - (embedding <=> $1) DESC` will not use it.
4. **Small tables do not need an index** — a seq scan is faster below a few thousand rows. Do not
   build the index until the table has data (this bites IVFFlat hardest).
5. **One distance function per index.** `vector_cosine_ops` will not serve an L2 query.

### Hybrid search (keyword + vector)

Postgres full-text search and vector search live in the same database and can be merged with
**Reciprocal Rank Fusion (RRF)** — the standard fix for the fact that exact alias matches ("ReactJS"
vs "React") beat semantic matches, and that keyword search beats vector search on skill names.

Plan: `ts_rank_cd` + `<=>` → RRF → top-k.

### Monitoring recall

Compare approximate results with exact search:

```sql
BEGIN;
SET LOCAL enable_indexscan = off;   -- exact search
SELECT …;
COMMIT;
```

If the approximate result set is missing rows the exact one finds, raise `ef_search`.

**Verified how** (2026-11-06): `https://github.com/pgvector/pgvector` — the README (index tuning,
half-precision, hybrid search, iterative scans, the zero-vector note).

**Gotchas**

- pgvector 0.7.0 added `halfvec`; 0.8.0 added iterative scans. We are on **0.8.7** — both available.
- `halfvec` needs the operator class `halfvec_cosine_ops`, not `vector_cosine_ops`.
- `maintenance_work_mem` decides whether the HNSW graph fits in memory during the build; the
  default (256 MB) forces a slow multi-pass build.
- `--shm-size` must be large enough for parallel index builds.
- On a dev machine the extension must be compiled for the host, or use the Docker image. Use the
  image.
