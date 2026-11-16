# T-050 · The years claim must not kill the analysis

- status: ready
- quest: Q5
- depends: T-047
- owner: -
- updated: 2026-11-16
- files: apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/app/prompts/profile.py, apps/ai/app/prompts/requirements.py, apps/ai/tests/chains/**, apps/ai/tests/golden/**

## Goal

**No single item can end an analysis.** The years claim stops being the last fatal path, the quote
locator stops losing a quote to a **line break**, and the JD chain gets the same per-item
exclusion the CV chain got. A real resume (and a real job description) must produce a **report**,
not a dead end — every time, not most of the time.

## Context you need

This is the **remainder of T-047**, which was accepted because every one of its `## Done when`
checks passed. These three findings came out of the manager's verification of that task, and the
first one is why a user's live run still died.

- **T-047 made the *items* droppable** — skills, roles, education and certifications whose claim
  or quote cannot be evidenced are excluded into the profile's `warnings` and the analysis
  continues. **The years claim is not an item**: `_resolve_years` sits outside any per-item guard
  in `apps/ai/app/chains/profile.py`, so when the model's years quote does not resolve, the whole
  analysis dies. The worker chose this deliberately (*"the years claim stays strict — it has no
  per-item bucket to drop into"*) and the reasoning is sound; the goal is simply not met while it
  holds.
- **The live proof** (the user's own run, with T-047's code in the container): job `032f2ad7`
  failed at 09:51:54 with *"The model cited evidence that is not in the document."* — the only
  fatal message left. Its two attempts: 853 in / 2165 out and 896 in / 5716 out.
- **The locator is one axis short.** A PDF's text layer puts each text run on its own line and
  renders headings letter-spaced (`'A B O U T  M E'`). The model reproduces a sentence as one line
  and **drops the separator** at a break. T-047's folding collapses whitespace **runs** to one
  space — that repairs a wrapped line, but not a quote that lost the separator. The manager
  captured the model's own quotes on that document:
  - `'School of Mechanical Engineering, KIITJul 2017 – Jun 2021Bachelor of Technology, Mechanical Engineering'`
  - `'Sri Chaitanya Techno School, VishakhapatnamMay 2013 – Apr 2016Intermediate — Science (MPC / BiPC)'`
  Both are the document's own words (*"found if only alphanumerics count: True"*) and both fail the
  folded comparison. The cost is visible in the profile: the manager's run kept **15 skills and
  dropped all 5 roles** (the titles), and the roles feed the seniority read and the narrative.
- **The CV says "5+ years"** — *"Passionate full-stack and mobile developer with 5+ years of
  experience…"* — and a model that writes *"5 years"* is quoting correctly but not byte-for-byte.

## Done when

- [ ] the **folded comparison ignores whitespace _presence_**, not only its amount: a quote that
      joins the document's line breaks without a separator resolves to the **original** span, and
      so does a letter-spaced heading (*"A B O U T  M E"* ↔ *"ABOUT ME"*) →
      `docker compose exec -T ai pytest -q tests/chains/test_evidence.py` → the new tests pass,
      and the offsets still point at the original text
- [ ] the tolerance still **rejects** a quote that is not in the document (a different word, another
      document) with the same fixed sentence → same command
- [ ] the **years claim can no longer kill an analysis**. Either the chain resolves the years
      evidence **in code** when the model's quote does not resolve — it looks for the document's own
      span that states the number, because *the code computes and the model explains* — or the
      years claim is excluded into the `warnings` and the scorer degrades deterministically. **The
      golden baseline must not move** either way →
      `docker compose exec -T ai pytest -q tests/chains tests/golden` → the new tests pass and the
      six metrics stay **1.000**
- [ ] the **repair prompt** names **which** claim failed (the kind, never the document's text) and
      says *character for character*, **including any `+`** → same command
- [ ] the **JD chain** gets the same per-item exclusion: a requirement that cannot be evidenced is
      excluded into the requirements' `warnings`, and it must **not** become a gap and must **not**
      change any existing golden pair's score → same command
- [ ] the whole ai suite is green: `docker compose exec -T ai pytest -q` → all pass, **no new
      skips**, and `docker compose exec -T ai ruff check .` + `ruff format --check .` → clean
- [ ] the api's contract did not change: `docker compose exec -T api pytest -q` → all pass, and
      `git diff --stat` touches **nothing** under `apps/api/`
- [ ] the **live check**: the manager's own document (a real PDF resume, a wrapped text layer, an
      em dash, `Postgres`/`K8s`/`JS`, a title that looks like a skill, and a skill outside the
      catalogue) completes **five times in a row** with no fatal error →
      `docker compose exec -T ai pytest -q tests/chains/test_profile.py -k live` → passes with a
      key, skips without one

## Files you may touch

- `apps/ai/app/chains/support.py` (the folded comparison, the repair prompt)
- `apps/ai/app/chains/profile.py` (the years claim), `apps/ai/app/chains/requirements.py`
  (the per-item exclusion)
- `apps/ai/app/prompts/profile.py`, `apps/ai/app/prompts/requirements.py`
- `apps/ai/tests/chains/**`, `apps/ai/tests/golden/**`

## Do not touch

- `apps/ai/app/scoring/**` — the score and the band do not change. If the years claim can be
  absent, the scorer's behaviour for "years unknown" must be **deterministic** and must not move
  any existing golden pair; if that needs a scoring change, say so in the report and keep it
  minimal.
- `apps/ai/app/matching/**`, `apps/ai/app/catalog/**` — the canonicaliser and the catalogue are
  right.
- `apps/api/**`, `apps/web/**` — the contract and the page do not change here.
- `apps/ai/app/analysis/**`, `apps/ai/app/evaluation/**` — the report and the gate are built and
  gated.
- The pinned dependency versions.

## Notes / gotchas

- **The rule:** the transcribe layer never guesses; the match layer never reads the document. And
  *an analysis dies only when the document is unusable* — an item that cannot be evidenced is
  excluded, and the exclusion is named.
- **Do not make the locator "accept anything".** The tolerance is whitespace and dashes only (and
  now whitespace *presence*). A quote with a different word must still be rejected.
- **Keep the index mapping.** The evidence span (`char_start` / `char_end`) is shown in the report
  (*"chars 120-180"*) and must point at the **original** text — a normalised search needs the map
  back, and the span grows with the quote.
- **If the years claim becomes optional, the score must say so.** The `experience_fit` factor
  reads the years value; a profile without years must degrade in a way a reader can understand, and
  the golden baseline must not move.
- **The exclusions must reach the user** — that is **T-048** (the payload and the page), not this
  task. This task only has to *produce* the warnings.
- **The manager's brief for T-047 was wrong about one thing** — it said *"the report already carries
  them"* (the chain's warnings). It does not; the warnings stop at the `extracted-profile`
  artefact. T-048's brief now carries it.

## Research notes

- **The manager's verification of T-047 (2026-11-16)** — the evidence for all three findings is in
  [`T-047-the-chain-must-survive-a-real-resume.md`](T-047-the-chain-must-survive-a-real-resume.md),
  under `## Manager review`. The instrumented re-runs of the chain against the user's PDF are
  quoted there.
- The document's character inventory is benign: an em dash (×7), an en dash (×7), an arrow, a middle
  dot and one non-breaking space — **no ligatures, no soft hyphens**. So the missing tolerance is
  not about exotic characters; it is about **line breaks**.
- The PDF's text layer splits words into separate runs (`'s k i l ls'` for the word *skills*), so
  the parsed text carries artefacts of its own — the quote the model sees is the artefact, and the
  matcher has to be tolerant of it.
- The chain's retry count is `AI_CHAIN_MAX_ATTEMPTS` (default 2 = one repair pass). T-047 made the
  repair pass **rare**; this task should make it rarer still, not remove it.
- The `llm_calls` ledger is deleted with the session, so the surviving rows are biased towards
  failures — do not read a failure rate from it.

## Work log

- 2026-11-16 manager s-2358: brief written from the manager's T-047 verification (the years claim
  was still fatal, the folded comparison was one axis short, the JD chain had no exclusion).

## Report

## Blocker

## Manager diagnosis

## Manager review
