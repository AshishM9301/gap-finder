# T-064 · The deterministic scan: skills, certs, years, levels, with exact spans

- status: ready
- quest: Q6
- depends: T-062, T-063
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/matching/models.py, apps/ai/app/analysis/certs.py, apps/ai/app/analysis/seniority.py, apps/ai/app/chains/support.py, apps/ai/app/core/config.py, apps/ai/app/schemas/profile.py, apps/ai/tests/matching/test_canonicalise.py, apps/ai/tests/analysis/test_plan.py

## Goal

The repo already owns a **deterministic extractor**: 350 canonical skills with 757 aliases, a
`Canonicaliser` that resolves exact → alias → normalised, 37 catalogue certifications, the
`TITLE_LEVELS` ladder and `number_forms` for years. Pointed at a document, that machinery can name
the skills, the certifications, the years and the role level **with exact spans** — instantly and
reproducibly.

"Good" means: a scan function returns a structured profile — skills, certifications, years, role
level — where **every item carries the verbatim span it was found at**, and two runs over the same
document produce the same bytes.

## Context you need

- `apps/ai/app/matching/canonicalise.py` — the resolver and its four indexes.
- `apps/ai/app/analysis/certs.py` — `cert_key`, `find_catalogue_cert`, `catalogue_certs`.
- `apps/ai/app/analysis/seniority.py` — `TITLE_LEVELS` and the title patterns.
- `apps/ai/app/chains/support.py` — `number_forms`, `find_number_span`, `require_number`.
- `apps/ai/app/schemas/profile.py` — the `CandidateProfile` shape the scan must fill.

## Done when

- [ ] `docker compose exec ai pytest -q tests/matching tests/analysis tests/chains` → all pass, plus
      the new cases
- [ ] A scan over a fixture CV returns the skills it evidences **with the exact span of each** —
      the span is the text that produced it, character for character, and a test asserts
      `full_text[span_start:span_end]` contains the matched term
- [ ] The scan is **deterministic**: two runs over the same document produce identical output
      (asserted byte-for-byte)
- [ ] The scan finds a skill the model missed: a fixture with "K8s" resolves to `kubernetes` through
      the alias table, and a test asserts it
- [ ] The scan **does not invent**: a term that is not in the document never appears in the scan's
      output, and a test asserts the output's every span locates in `full_text`
- [ ] Years resolve through `number_forms` (a document saying "three years" yields `3`) and the role
      level resolves through `TITLE_LEVELS`
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/matching/canonicalise.py`, `models.py`
- `apps/ai/app/analysis/certs.py`, `seniority.py`
- `apps/ai/app/chains/support.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/app/schemas/profile.py`
- `apps/ai/tests/matching/test_canonicalise.py`, `apps/ai/tests/analysis/test_plan.py`,
  `apps/ai/tests/chains/`
- new fixtures under `apps/ai/tests/matching/fixtures/`

## Do not touch

- `apps/ai/app/matching/matcher.py` — the four buckets are unchanged; the scan feeds them, it does
  not replace them
- `apps/ai/app/scoring/**` — the score, the weights and the bands do not change
- `apps/ai/app/chains/profile.py`, `requirements.py` — the chain still exists until T-068
- `apps/ai/app/services/pipeline.py` — this task adds a capability, it does not rewire the pipeline
- `apps/api/**`, `apps/web/**`

## Notes / gotchas

- **This task adds; it does not rewire.** The chain is still the production path when this task
  lands. The manager will schedule the switchover. Building it as an additive module with its own
  tests is the whole point.
- **Word boundaries matter.** The version fold is deliberately narrow so `s3`, `ec2`, `k8s`, `oauth2`
  and `c++` never fold. The scan must not match `s3` inside `s3bucket` or `go` inside `going`.
- **The scan must not invent.** Every returned item must be traceable to a span. This is the property
  that makes the whole quest work — an invented skill is a false match, which is as harmful as a
  false gap.
- A skill listed twice is **one skill**, and the **first** span is kept — the matcher already relies
  on that rule ("first evidence wins"); keep the scan consistent with it.
- **The catalogue is the vocabulary.** A term outside the 350 is simply not found. That is the known
  limit and `T-065` addresses the score-critical part of it.

## Research notes

- `apps/ai/app/matching/canonicalise.py` refuses a self-contradicting catalogue with
  `CatalogueError` — that check stays and the scan must go through the canonicaliser, not around it.
- `docs/research/06-the-splitter-and-rag-recall.md` — why a deterministic scan (not a retriever) is
  the right discovery mechanism here. **Do not re-derive it.**
- T-060's coverage number is the gate on this task: if the catalogue's real coverage is low, the
  manager will re-scope.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
