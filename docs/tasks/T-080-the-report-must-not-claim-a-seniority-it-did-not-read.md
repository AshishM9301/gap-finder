# T-080 · The report must not claim a seniority it did not read

- status: ready
- quest: Q6
- depends: T-079
- owner: -
- updated: 2026-11-25 14:10
- files: apps/ai/app/scoring/scorer.py, apps/ai/app/analysis/report.py, apps/ai/app/analysis/narrative.py, apps/ai/app/prompts/, apps/api/app/, apps/api/tests/, apps/web/src/lib/api/client.ts, apps/web/src/lib/report/view.ts, apps/web/src/lib/report/view.test.ts, apps/web/src/components/report/score-header.tsx

## Goal

When the analysis **could not read** the candidate's level, the report must say that — not state a
level it does not know. Today the score carries the degradation (T-079) but the **page states it as
a fact about the candidate**: *"Seniority delta **+1** — the title ladder: +1 under the job's
level"*. The truth is *"we could not read your title"*, and the score is **10 points lower** for
that reason alone.

## Context you need

- **Where the claim is made**: `apps/web/src/lib/report/view.ts::factorRows()` renders six factor
  rows; two of them are the deltas:
  - *"Experience delta — Years required minus years evidenced, clamped to -1..+1"*
  - *"Seniority delta — The title ladder: +1 under the job's level, -1 over it."*
- **What T-079 changed**: the scorer now resolves an absent seniority input to the **worst case**
  (`+1`, `experience_fit` 0.5, ten points) instead of a silent `0`. The stored
  `ScoreFactors.seniority_delta` is that resolved number — and the number **cannot be told apart**
  from "the candidate really is a level below".
- **The manager's measurement** (2026-11-25, verifying T-079): a profile with **no roles** and no
  level word scores **10 points lower** than one with a title that states the same level; the
  recorded golden pair-07 moves **30.0 → 20.0**; and **nothing tells the user** — the web app does
  not render `report.warnings` at all (that is **T-072**'s subject: the page's own note covers only
  the catalogue's exclusions).
- **The lie is pre-existing**: before T-079 the same row claimed *"0 — at the same level"*, which
  was equally false. T-079 changed the **direction** of the lie and made it cost the candidate ten
  points.
- The **narrative** is written by the model from the computed facts (`apps/ai/app/analysis/
  narrative.py`): it sees `experience_fit: 0.500` and can therefore invent a *reason* — *"your
  experience is light for this role"* — that is not true either. The fact it needs is missing.

## Done when

- [ ] the payload says **which inputs were not read** — the score keeps its number and the report
      carries the **degradation** alongside it →
      `docker compose exec -T ai pytest -q tests/scoring tests/analysis` → the new test passes
- [ ] the **page** does not state a level it did not read: the factor row says the input was **not
      read** (in the project's own voice) and the reason the score moved is visible →
      `cd apps/web && pnpm test` → the new test passes
- [ ] a report whose inputs **were** read is **unchanged** — the same six rows, the same wording,
      the same numbers → same command
- [ ] the **Markdown download** carries the same line, so the two surfaces cannot drift →
      `docker compose exec -T api pytest -q` → the test passes
- [ ] the **narrative** is given the fact, so it cannot invent a reason: a model turn with the
      degradation in its facts does not claim the candidate is under-level →
      `docker compose exec -T ai pytest -q tests/analysis` → the test passes
- [ ] the score's formula, its weights and its three bands **do not change** (`AD-006`) — the
      numbers are the same as T-079 leaves them →
      `docker compose exec -T ai pytest -q tests/golden` → `score_stability` stays **1.000**
- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all **0**
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/scoring/scorer.py` (the factor that records the degradation), `apps/ai/app/analysis/
  report.py` (the payload), `apps/ai/app/analysis/narrative.py` and `apps/ai/app/prompts/` (the fact
  the narrative is given)
- `apps/api/app/**` (the payload's schema and the Markdown), `apps/api/tests/**`
- `apps/web/src/lib/api/client.ts` (the report type), `apps/web/src/lib/report/view.ts` and its test,
  `apps/web/src/components/report/score-header.tsx`

## Do not touch

- `apps/ai/app/scoring/weights.py` and the score's **formula** — the numbers do not change
  (`AD-006`); this task changes what the report **says** about them.
- `apps/ai/app/matching/**`, `apps/ai/app/chains/**` — the scan and the chains are T-064/T-068's.
- `apps/ai/tests/golden/**` — T-069's; no label and no baseline moves here.
- The pinned dependency versions.

## Notes / gotchas

- **Do not change the score.** The ten points are T-079's ruling and they are right: the report may
  understate readiness, it may not overstate it. This task makes the report **honest about why**.
- **The wording is the project's voice**: the page says a limitation of the analysis once, quietly —
  *"we could not read your title, so the score does not give you the benefit of the doubt"* — in the
  same spirit as T-072's *"the end of the section 'Skills' in your resume was not read"*.
- **The degradation must travel with the number.** The factor rows are a fixed grid; a row that
  changes shape must keep the grid's quiet look (no alarm, no colour beyond what the page already
  uses for a limitation).
- The api's generated types are **stale** (a known backlog item) — the report type is hand-written
  in `apps/web/src/lib/api/client.ts`; update it there and do not regenerate the whole spec in this
  task.
- The **Markdown** already prints the factors; assert the new line there so the download and the
  page cannot drift apart.

## Research notes

- **Found by the manager, 2026-11-25** (verifying T-079). The manager's own probe of the four
  cases: *no roles at all* → `None` → the scorer resolves it to `+1`; *Junior Developer* → `+1`;
  *Senior Engineer* → `0`; *Intern* → `+1`. The score for an absent input is **10 points lower**
  than for a profile with the same title, and the page says *"+1 under the job's level"*.
- The same principle, the other factor: the **years** rule is *lenient* where the seniority rule is
  strict (`years_evidence is None → experience_delta = 0.0` → the candidate gets the benefit of the
  doubt). That branch is **unreachable today** (`CandidateProfile.years` is required, and the scan
  refuses a document with no years), so it is a **backlog** line, not this task.

## Work log

- 2026-11-25 manager s-1400: brief written from the T-079 verification.

## Report

## Blocker

## Manager diagnosis

## Manager review
