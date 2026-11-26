# T-081 · The switchover: the live path uses the deterministic scan

- status: ready
- quest: Q7
- depends: none
- owner: -
- updated: 2026-11-26
- files: apps/ai/app/services/pipeline.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/tests/services/, apps/ai/tests/queue/, apps/ai/tests/golden/, docs/API.md, docs/ARCHITECTURE.md

## Goal

The live analysis path stops asking a model to **extract**. `apps/ai/app/chains/profile.py` and
`apps/ai/app/chains/requirements.py` are replaced by the **deterministic scan** already built
(T-064…T-079): `scan_document(...)` on the resume and on the JD → `profile_from_scan(...)` +
`scan_document(..., suppress_issuer_skills=True)` on the JD → `Requirements`. The result is the
**same** `CandidateProfile` + `Requirements` the pipeline already consumes, every claim still
carries a real span, and the match table, the score, the report, the self-check gate and the privacy
promise are untouched. **No extraction call appears in `llm_calls`.**

## Context you need

- `apps/ai/app/matching/canonicalise.py` — `scan_document`, `profile_from_scan`, `ScanError`, the
  certification scan, the level scan, and **T-079's `level` hint** (`seniority_delta(...,
  level=result.level)`).
- `apps/ai/app/services/pipeline.py` — the pipeline's call sites for `extract_profile` /
  `extract_requirements`, the `scan` already computed for T-070, and `seniority_delta(jd_text,
  profile)` at `score_match_table`.
- **T-064's contract** (recorded in `docs/quests/Q6-exact-and-fast.md`, `docs/EVAL.md` §2/§4 and
  T-078's notes): a scan skill's `name` is a catalogue **canonical**, the evidence span is its
  citation, a scan certification's `name` is a catalogue label **or** the JD's own wording (T-077),
  `roles` is empty (a rule cannot tell an employer from a technology — T-066) and `scan.level` is a
  **separate hint**.
- **The already-verified path**: the golden gate's `run_pair` builds exactly this scan and scores
  it (`golden_gate.py`, T-069) — **the code to copy**, not to invent.
- The scan's own honesty: what it cannot see becomes `unmapped` (a question, never a gap) or a
  warning, never a silent gap; a document with **no years** raises `ScanError`; the section budget
  (T-063) still applies and names what it did not read (`document_unread`, `document_truncated`).

## Done when

- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips (and `docker compose exec -T
      api pytest -q` → all pass)
- [ ] **no extraction call**: a real document + JD run through the pipeline; `llm_calls` for that
      job contains **no `extract_profile` and no `extract_requirements`** row →
      `docker compose exec -T ai pytest -q tests/queue` plus a test asserting the ledger's steps
- [ ] the report is **the same**: on the 22 golden pairs, and on one real resume-shaped document,
      the scan-built profile yields the same match table and the same score as a hand-built one
      where the inputs agree → `docker compose exec -T ai pytest -q tests/golden` → **PASS**
- [ ] **`scan_diagnostics` is recorded** (T-070) from the scan-built table (the existing call
      already reads it; no change needed, but the test must prove it still fires)
- [ ] **`score_stability` stays `1.000`** and the baseline `golden-v2` is untouched; `AD-006`
      holds; `docs/PLAN.md` §5's formula still matches
- [ ] **nothing the scan cannot see disappears**: `unmapped`, `warnings`, `document_unread`,
      `document_truncated`, `judgements` are unchanged in shape (a scan-sourced profile simply
      stops producing model-dropped claims, which were a `warnings` entry)
- [ ] the **timing** is recorded, not asserted here: `scripts/measure_extraction.py` runs and the
      numbers are pasted in the report (**T-083/Q7's acceptance measures the under-60 s line**)
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
- [ ] `scripts/check-drift.ps1` → no drift

## Files you may touch

- `apps/ai/app/services/pipeline.py`
- `apps/ai/app/chains/profile.py`, `apps/ai/app/chains/requirements.py` — only to leave the model
  path in place as an opt-in, or to reduce them to re-exports; **not** to change what the chain
  validates if anything still calls it
- `apps/ai/tests/services/`, `apps/ai/tests/queue/`, `apps/ai/tests/golden/`
- `docs/API.md`, `docs/ARCHITECTURE.md` (the wording that says extraction is a model call)

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**`, `apps/ai/app/analysis/**` (the scan, the
  matcher, the scorer, the report, the narrative's fallback) — they are already verified
- `apps/ai/app/evaluation/**`, `apps/ai/tests/golden/**`'s fixtures and `baseline.json` (T-069's;
  no label or baseline moves here — `golden-v2` stays `golden-v2`)
- `apps/ai/app/observability/usage.py`, `apps/ai/app/services/session_endpoints.py` (T-070's; the
  counts are unchanged)
- `apps/api/**`, `apps/web/**`
- The pinned dependency versions; `docs/PLAN.md` §5 (the scoring formula)

## Notes / gotchas

- **A document with no stated years**: `profile_from_scan` raises `ScanError`. Decide the honest
  path (a fixed sentence + no score, or years = unknown → the existing `years_evidence=None`
  conservative rule in `scorer.py`) and **write it down**; the current model chain *computes* the
  years in code when it can, so read `resolve_years` before deciding.
- **`roles` is empty** → `seniority_delta` returns `None` → the scorer resolves `+1` **unless** the
  caller passes `level=result.level` (T-079/T-080). The golden gate does this; do the same.
- **A requirement the catalogue cannot name** is a *wording* requirement (T-065/T-077), never a
  dropped one; `match_recall`'s honest floor is `unmapped`.
- **What the model contributed before is no longer there**: a model-dropped claim used to add a
  warning; now there is no model to drop it. Nothing user-derived is lost — the scan names what it
  could not read.
- Keep the **model path** reachable if it already is (a flag), because the manager may want to
  compare; but the default after this task is the scan.

## Research notes

- **Q6's evidence, all measured**: the golden gate replays the scan and passes (golden-v2: recall
  1.000, precision 1.000, citations 1.000, `label_agreement` 0.909 on pairs 05/22, checks 1.000,
  `score_stability` 1.000); 90 profile skills across the 22 pairs, **0 unresolved**; all 93 spans are
  document slices.
- **T-060's measurement**: ~99 % of the wall clock is model time; two extraction calls are ~98 %.
  Removing them is the largest single lever.
- **T-071**: the narrative already ships the deterministic `fallback_narrative`, and the critic is
  advisory and late — so after this task the only model calls are the **late polish** and the
  optional critic.

## Work log

- 2026-11-26 manager s-1140: brief written for Q7; the switchover is Q6's last acceptance line,
  moved here.

## Report

## Blocker

## Manager diagnosis

## Manager review
