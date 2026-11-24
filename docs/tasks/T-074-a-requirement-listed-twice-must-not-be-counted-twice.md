# T-074 · A requirement listed twice must not be counted twice

- status: ready
- quest: Q6
- depends: T-065
- owner: -
- updated: 2026-11-24
- files: apps/ai/app/matching/matcher.py, apps/ai/app/matching/models.py, apps/ai/app/chains/requirements.py, apps/ai/tests/matching/test_matcher.py, apps/ai/tests/chains/test_requirements.py

## Goal

A model that lists the same requirement twice must not make the report say it twice. The report's
counts — **"4 matched, 3 gaps"** — are the numbers a user reads; they must count **requirements**,
not the model's repetitions.

## Context you need

- **The profile side already has this rule**: *"a skill listed twice is **one** skill, and the
  **first** span is kept — the matcher already relies on that rule ('first evidence wins')"*. The
  **requirement** side never had it.
- **What the manager measured (2026-11-24, verifying T-068)**: on a realistic JD, one of four live
  runs came back with **every skill listed twice** (17 entries for 10 skills). The chain passes them
  on and the matcher turns them into rows:
  ```
  the requirement list has 4 entries (2 unique)
  matched rows: [('Python', 'python'), ('Python', 'python')]
  missing rows: [('Docker', 'docker'), ('Docker', 'docker')]
  the report would say: matched 2 / missing 2
  ```
  for a CV with **one** skill and a JD with **two** requirements.
- The **score** is not corrupted: the scorer counts `matched` and `missing` rows on both sides of
  the ratio, so the numerator and the denominator double together and the **band** is right. The
  **display** is wrong, and the **gap list repeats** — which is the part a user reads.
- `T-068`'s new JD prompt made completeness explicit (*"completeness matters more than brevity"*),
  so a repetition may now be more likely — and the JD prompt is `p3` (the model names a **line**, the
  code finds the span).
- The buckets and the canonicalisation do not change; this is the **row list**.

## Done when

- [ ] the **requirement list is de-duplicated by canonical name**, keeping the **first** row (the
      matcher's own "first evidence wins" rule) → `docker compose exec -T ai pytest -q tests/matching`
      → the new test passes: a JD that lists *Docker* twice yields **one** row for it
- [ ] the **counts** follow: a CV with one skill against a JD that lists *Python, Docker, Python,
      Docker* reports **matched 1 / missing 1** (not 2 / 2) → same command
- [ ] the **de-duplication is visible**: the repetition is **named** in the table's warnings (the
      report says the model listed it twice) — a silent de-duplication would hide the model's
      behaviour → same command
- [ ] the four buckets stay a **partition** and `requirement_count` still equals
      `matched + missing + requirement-side unmapped` — the existing coverage check must still pass →
      same command
- [ ] the **score** does not move for any golden pair → `docker compose exec -T ai pytest -q
      tests/golden` → the six metrics stay **1.000** and the baseline is untouched
- [ ] the chain may also de-duplicate **before** the matcher (the warning is then the chain's) — but
      **not both**: the warning must appear exactly once → same command
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/matching/matcher.py`, `models.py`
- `apps/ai/app/chains/requirements.py` (only if the de-duplication happens there)
- `apps/ai/tests/matching/test_matcher.py`, `apps/ai/tests/chains/test_requirements.py`

## Do not touch

- `apps/ai/app/scoring/**` — the score does not change; it is already correct.
- `apps/ai/app/chains/support.py`, `prompts/**` — the prompt and the span resolution are T-068's.
- `apps/web/**` — the page renders the counts it is given.
- The pinned dependency versions.

## Notes / gotchas

- **De-duplicate by the canonical name, not by the text**: *"K8s"* and *"Kubernetes"* are one
  requirement. The canonicaliser already knows they are the same row.
- **Keep the first**, like the profile side. The first row is the one whose evidence the model gave
  first.
- **A requirement that resolves to nothing** (the catalogue cannot name it) is de-duplicated by its
  **wording**, not by a canonical name — two different unresolvable names are two questions.
- **Name the repetition, do not hide it.** The model repeating a requirement is a small signal about
  the model's answer; the report already has a channel for that (`warnings`).

## Research notes

- **Found by the manager, 2026-11-24** (verifying T-068), while measuring the JD call's cost: one
  of four live runs returned the requirement list twice over. The measurement output and the
  inflated table are in the task file's `## Manager review` for T-068.
- The profile side's rule (T-031/T-064) is the precedent: *"A skill listed twice is **one** skill
  with its first span - the matcher's own rule."*

## Work log

- 2026-11-24 manager s-1500: brief written from the T-068 verification (the manager's measurement
  surfaced it).

## Report

## Blocker

## Manager diagnosis

## Manager review
