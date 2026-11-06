# Q3 · Matching & score

- **status:** planned
- **goal:** skills match, the score is computed by code, gaps become courses and certifications, and
  the result passes the self-check gate.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-030 | Skill catalogue seed (~300 skills: software engineering + data) | ready | T-003 |
| T-031 | Canonicalisation + the matcher (exact, alias, hybrid retrieval) | ready | T-022, T-030 |
| T-032 | The score formula + the factors + the bands | ready | T-031 |
| T-033 | The gap list + required-vs-preferred certifications | ready | T-031, T-032 |
| T-034 | The learning plan: courses, order, prerequisites, hours, cost | ready | T-030, T-033 |
| T-035 | The self-check gate: deterministic checks + critic + repair + low confidence | ready | T-026, T-033 |

## Acceptance

- The same input produces the **same score** five times in a row.
- Every gap cites the JD span that requires it — a gap without evidence fails the gate.
- Every JD skill appears exactly once in matched ∪ missing ∪ excess.
- Every missing skill with a catalogue entry maps to at least one course; certifications are marked
  required or preferred, with a source.
- A deliberately corrupted report (a gap with no evidence, a score that does not match its factors)
  is **rejected** by the gate, gets one repair pass, and — if it still fails — ships with
  `low_confidence: true` and the failed check names.

## Notes

- **The score is code.** `docs/PLAN.md` §5 holds the formula; the weights live in one config file.
- The catalogue must be **alias-rich** — with embeddings off, alias coverage is the fuzzy matcher.
- The critic uses a **different model** from the generator, and a different role, and it stays
  advisory until its agreement with the human labels is measured (that measurement is part of the
  golden-eval work in Q4).
- One repair pass, then ship with low confidence. Never an infinite judge loop.
