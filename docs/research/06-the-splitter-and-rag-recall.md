# 06 — The splitter, the vector store, and RAG recall

**Question.** Can the project use LangChain's document loaders and text splitters, and should it put
the document in a vector store and compare it with the job description?

**Answer.** The packages are not installed, the vector store is the wrong tool for the score, and the
literature is explicit about the one thing a vector store cannot do here.

## What is actually installed (checked 2026-11-18)

| Package | Version | What it contains |
|---|---|---|
| `langchain` | 1.4.9 | **one module**: `langchain/__init__.py`. **No `text_splitter`, no `document_loaders`.** |
| `langchain-core` | 1.7.6 | `langchain_core/document_loaders/` holds only `base.py` (the `BaseLoader` ABC), `blob_loaders.py`, `langsmith.py` — **no concrete PDF/DOCX/TXT loaders**. |
| `langchain-text-splitters` | **not installed** | a **separate distribution**, latest **1.1.3** (uploaded 2026-10-02 — not a prerelease, so rule 5 is satisfiable), requires `langchain-core<2.0.0,>=1.4.7` — **compatible** with the pinned `langchain-core==1.7.6`. Contents: `character.py` (`RecursiveCharacterTextSplitter`), `markdown.py` (`MarkdownHeaderTextSplitter`), `html.py` (`HTMLSectionSplitter`), `json.py`, `jsx.py`, `latex.py`, `python.py`, `base.py`. |

Consequences:

- `from langchain.text_splitter import MarkdownHeaderTextSplitter` → **ImportError**. The correct
  path is `from langchain_text_splitters import ...`, and the package must be added (pin it exactly;
  confirm `latest` is not a prerelease — 1.1.3 is clean).
- `from langchain.document_loaders import ...` → **ImportError**.
  `langchain_core.document_loaders` has only the ABC, which `apps/ai/app/parsers/base.py` already
  imports.
- The concrete loaders live in `langchain-community` (unpinned; drags in `unstructured`,
  `pdfplumber`, `docx2txt`) or, in v1, in partner packages. The repo deliberately built its own
  parser — magic-byte checks, the local OCR fallback, the quality flags and the **global character
  offsets** — see `apps/ai/app/parsers/`. Swapping it would cost the offsets the evidence system
  depends on.
- **`similarity_search`, `VectorStore`, `PGVector`, `langchain_postgres`: zero matches anywhere in
  `apps/ai`.** `langchain-postgres` is not installed; the repo's own `vector_search` in
  `apps/ai/app/retrieval/store.py` is raw SQL with `SET LOCAL hnsw.iterative_scan = strict_order`.

## The repo's own chunker beats LangChain's splitter here

`apps/ai/app/retrieval/chunking.py` already does what a generic splitter does, in the currency this
codebase needs:

- chunks carry the **global** `char_start`/`char_end` (`base_offset + start`), in the same coordinate
  system as `full_text`
- the **page** metadata is preserved, plus a `section` field
- with `overlap = 0` the concatenation reproduces the parsed text **exactly** — and a test asserts it

LangChain's one advantage is `chunk_overlap=200` by default: **a quote spanning a boundary appears
whole in one chunk.** That is real, and it is why the chunker's "exactly reproduces" contract would
have to be traded away if the repo ever adopts it. Two limits of the current chunker to remember:
it is **page-scoped** (`_spans` runs per page, so a chunk never crosses a page) and its section
heuristic requires **≥80 % uppercase**, so `_section_for` returns `""` for a title-case heading like
"Experience" — that is the gap `T-062` closes.

## What the literature says about retrieval here

| Finding | Source |
|---|---|
| "A frequent failure mode in which the correct document is retrieved but the page or chunk that contains the answer is missed, **leading the generator to extrapolate**" — i.e. a hallucinated answer where the evidence was not in the chunk | *Decomposing Retrieval Failures in RAG for Long-Document Financial Question Answering*, arXiv 2602.17981 |
| **~60 % of RAG failures are retrieval failures**, not generation failures | widely reported in the RAG evaluation literature |
| **Recall** is the metric that predicts context completeness; low recall is a named failure mode | *A complete guide to RAG evaluation*, Evidently |
| "Performance is highest when relevant information occurs at the very start or end of the context, and **rapidly degrades** when models must reason over information in the middle" — even for explicitly long-context models | Liu et al., *Lost in the Middle*, TACL 2024 (arXiv 2307.03172) |
| Failure taxonomy: **query mismatch**, **retrieval noise** | *Engineering Better Retrieval for RAG*, SciPy Proceedings |
| Multi-part tasks are handled by **query decomposition** — one query per sub-question | TableRAG, PruneRAG, AtomicRAG, DER-RAG |

## The conclusion this project keeps

> **Discovery needs completeness; retrieval optimises for relevance. Never let a retriever decide what
> a gap is.**

A gap-finder's `missing` bucket is *defined* by what was **not** found. Anything a retriever fails
to surface becomes a false gap — with no exclusion, no warning and no `low-confidence` badge. That is
the worst failure class in this product.

So retrieval has exactly two jobs here:

1. **Propose** candidates for the `unmapped` bucket — the one place the alias table provably runs
   out ("K8s orchestration" → `kubernetes`, "CI/CD pipelines" → `ci-cd`). The proposal is then
   **verified by the scan**: the catalogue skill's alias must actually appear in the document.
   *The vector store proposes; the scan disposes.*
2. **Find evidence for a requirement you already know about** — per-requirement retrieval, never one
   query for the whole JD. That is the literature's own answer (query decomposition) and it removes
   the recall problem entirely, because you iterate over a known list.

Both are **parked** until an embedding provider exists (`AD-007b`). Nothing in Q6 depends on them.

## The redaction gap this research also found

`apps/ai/app/llm/pii.py` detects exactly five things: email, IP, credit card, MAC address, URL.
**Free-form person names are not regex-detectable** — the module says so itself, and the chains call
`redact_text(model_text)` **with no names** (`chains/profile.py:108`, `chains/requirements.py:91`).
There is also **no phone detector**. So the candidate's name, phone number, employer names and school
names reach the provider **in the clear**, on every analysis. `redact_names` exists in `pii.py` and is
never wired. Under the product's own policy ("the name, phone, social links and company names are
private") that is a live gap — it is a privacy fix, not an accuracy one, and it is parked with the
rest of Q6's tail.
