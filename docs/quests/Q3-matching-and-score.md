# Q3 · Matching & score

- **status:** done (2026-11-15 — every task verified by the manager: **T-030** … **T-035**)
- **goal:** skills match, the score is computed by code, gaps become courses and certifications, and
  the result passes the self-check gate.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-030 | The skill catalogue: ~300 alias-rich skills, seeded and versioned | done | T-004 |
| T-030b | The course and certification coverage (the catalogue's long tail) | done | T-030 |
| T-030c | The catalogue's missing common skills (Node.js and the rest) | done | T-030, T-030b |
| T-031 | Canonicalisation + the matcher (exact → alias → normalised, no model) | done | T-022, T-030 |
| T-032 | The score: the formula, the factors, the bands (code, never the model) | done | T-031 |
| T-033 | The gaps + the required-vs-preferred certifications + the `analyses` row + the wiring | done | T-031, T-032 |
| T-034 | The learning plan: courses, order, prerequisites, hours, cost | ready | T-030, T-033 |
| T-035 | The self-check gate: six checks + one repair pass + `low_confidence` | done | T-026, T-033, T-034 |

Each task has a file with runnable `## Done when` checks: [`T-030`](../tasks/T-030-skill-catalogue-seed.md) ·
[`T-030b`](../tasks/T-030b-course-and-certification-coverage.md) ·
[`T-030c`](../tasks/T-030c-the-catalogue-s-missing-common-skills.md) ·
[`T-031`](../tasks/T-031-canonicalisation-and-the-matcher.md) ·
[`T-032`](../tasks/T-032-the-score-formula-and-bands.md) ·
[`T-033`](../tasks/T-033-gaps-and-certifications.md) ·
[`T-034`](../tasks/T-034-the-learning-plan.md) ·
[`T-035`](../tasks/T-035-the-self-check-gate.md)

## Acceptance

- The same input produces the **same score** five times in a row.
- Every gap cites the JD span that requires it — a gap without evidence fails the gate.
- Every JD requirement appears exactly once in **matched ∪ missing ∪ unmapped** — the match table has
  four buckets (T-031): `excess` is the profile-side set, and an **unmapped** requirement (one the
  catalogue cannot resolve) is a *question*, not a gap, so it is never counted as a missing skill.
- Every missing skill **whose catalogue entry carries a course** maps to that course; a gap with no
  course is **still a step** in the plan, with no help attached — the gap is the fact, the courses
  are the help. (The catalogue's long tail below importance 0.6 has no course; the importance ≥ 0.6
  set is at 100 % — T-030b's priority.)
- The certifications are marked **required** or **preferred**, each with a source.
- A deliberately corrupted report (a gap with no evidence, a score that does not match its factors)
  is **rejected** by the gate, gets one repair pass, and — if it still fails — ships with
  `low_confidence: true` and the failed check names.
- **Q3 is complete** (2026-11-15): T-030 … T-035, every task verified by the manager.

## Notes

- **The score is code.** `docs/PLAN.md` §5 holds the formula and `AD-011` made it total; the
  weights live in **one config file** and are **versioned**, so a change to the product's scoring is
  a visible diff and not a silent one. The model may *explain* the number; it never computes it
  (`AD-006`). A number that changes because the temperature changed is a bug.
- The catalogue must be **alias-rich** — with embeddings off (`AD-007b`), alias coverage **is** the
  fuzzy matcher. A skill with no aliases can only be matched by an exact string.
- **The matcher is code too** — exact → alias → normalised, and **no model call**. Every row of the
  match table says *why* it matched (the canonical skill and the alias that did it). A skill that
  cannot be resolved is reported as **unmapped**, never invented into a catalogue entry.
- The critic uses a **different model** from the generator, and a different role, and it stays
  advisory until its agreement with the human labels is measured (that measurement is part of the
  golden-eval work in Q4).
- One repair pass, then ship with low confidence. Never an infinite judge loop.
- **A gap without evidence is a failed report.** Every gap carries the JD's span; the evidence is
  what the gate checks, not decoration.
- **A missing certification is a hard gate**, not a gradient: `cert_gate` drops to 0.0 and the band
  with it. Required and preferred certifications are marked as such, each with a source.
- **Over-qualifying is not a penalty** — `experience_delta` and `seniority_delta` go negative when
  the candidate exceeds the requirement, and `experience_fit` only counts the positive side.
- **The learning plan comes from the catalogue**, never from a model: a model would invent courses,
  URLs and prices, which is exactly what the catalogue exists to prevent.
- **A gap's course may be a tutorial, not a video course.** 25 of the catalogue's courses are
  official documentation or tutorial sites (MDN, nginx.org, numpy.org, nextjs.org/learn, the AWS and
  Google docs) — real, with real hours, labelled by their provider. When a skill has **both**, the
  plan should put the **video course first**: the user asked how to learn, not where the
  documentation lives.
- The **`analyses` table is AI-owned** (the ai service's own Alembic tree, `alembic_version_ai`) and
  its `payload` is served **verbatim** by the api — the api must not reshape it.

