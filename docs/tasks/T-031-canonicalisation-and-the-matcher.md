# T-031 · Canonicalisation + the matcher

- status: ready
- quest: Q3
- depends: T-022, T-030
- owner: -
- updated: 2026-11-12
- files: apps/ai/app/matching/**, apps/ai/app/catalog/**, apps/ai/tests/matching/**, apps/ai/app/retrieval/**

## Goal

Free text becomes a canonical skill, and the candidate's skills meet the JD's requirements. The
output is a **match table**: for every requirement, whether it is matched, missing or excess — each
with the span that proves it.

## Context you need

- The catalogue (T-030) holds the canonical names and the aliases.
- **Embeddings are OFF** (`AD-007b`) — this matcher is **exact → alias → normalised**, and nothing
  else. No model call, no vector search.
- The two chains (T-024/T-025) give you the profile's skills and the JD's requirements, **each with
  its evidence span** (the document span and the JD span).
- The artefact kind is `match-table` ([`docs/AGENT_PROTOCOL.md`](../AGENT_PROTOCOL.md) §9) and it is
  a file under `data/artifacts/{job_id}/`, written once and hashed.
- The chunks (T-022) are the retrieval substrate: when a skill name is ambiguous, the chunk that
  mentions it is the evidence to look at.

## Done when

- [ ] `docker compose exec ai pytest -q tests/matching` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] canonicalisation maps free text to a canonical skill: exact (`postgresql`), alias
      (`psql` → `postgresql`), and normalised (`PostgreSQL 16`, `Postgres`, `postgresql` → the same
      canonical name) — each case tested
- [ ] free text with **no** catalogue entry is **not** invented into one — it is reported as
      unmapped, and the report says so
- [ ] the matcher matches a profile skill against a JD requirement **only** when they canonicalise
      to the same skill — a requirement for `kubernetes` is **not** matched by a profile that only
      mentions `docker`
- [ ] **every JD requirement appears exactly once** in `matched ∪ missing ∪ excess` — a test asserts
      the three sets are disjoint and complete (the coverage invariant the gate checks)
- [ ] **every match carries evidence on both sides**: the JD span for the requirement and the
      document span for the skill that satisfied it. A match with only one side is refused
- [ ] every **missing** requirement carries the JD's span (a gap without evidence fails the gate)
- [ ] the profile's skills that no requirement asks for are the **excess** — with their document span
- [ ] the matcher is **deterministic**: the same profile and the same JD produce the same match table,
      five times in a row, byte for byte
- [ ] the match table is written as an artefact under `data/artifacts/{job_id}/` with its sha256
- [ ] **no model call happens in the matcher** — a test asserts the `llm_calls` count does not change
      while matching
- [ ] a skill that appears in **both** the resume and the JD is matched once, not twice

## Files you may touch

- `apps/ai/app/matching/**` (the canonicaliser, the matcher, the match table)
- `apps/ai/app/catalog/**` (read-only lookups)
- `apps/ai/app/retrieval/**` (the chunk lookups the matcher may need)
- `apps/ai/tests/matching/**`

## Do not touch

- `apps/api/**`.
- `apps/ai/app/chains/**` (T-024/T-025) — the matcher consumes their output; it does not change it.
- `apps/ai/app/llm/**` (T-020).
- The pinned dependency versions.

## Notes / gotchas

- **The matcher is code, not a model.** It must be explainable: every row says *why* it matched
  (the canonical skill and the alias that did it).
- **Order matters for the canonicalisation**: exact first, then the alias table, then the
  normalisation (case, punctuation, whitespace, trailing versions like "16"). A skill that matches by
  an alias must record **which** alias.
- **Do not drop an unmapped skill silently.** It belongs in the report as unmapped, because a
  requirement the matcher could not resolve is a *question*, not a gap.
- **The coverage invariant is the point of this task**: a JD skill that is neither matched nor
  missing nor excess is a bug that would quietly change the score.
- **Excess is information, not a problem.** The profile's extra skills are shown, not penalised.
- The match table is an **artefact** (a file with a hash), not a table row — the report points at it.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
