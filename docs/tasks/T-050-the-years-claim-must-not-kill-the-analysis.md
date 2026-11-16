# T-050 · The years claim must not kill the analysis

- status: done
- quest: Q5
- depends: T-047
- owner: -
- updated: 2026-11-16 23:45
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

- [x] the **folded comparison ignores whitespace _presence_**, not only its amount: a quote that
      joins the document's line breaks without a separator resolves to the **original** span, and
      so does a letter-spaced heading (*"A B O U T  M E"* ↔ *"ABOUT ME"*) →
      `docker compose exec -T ai pytest -q tests/chains/test_evidence.py` → **14 passed** (the three
      new ones: `KIITJul 2017 … Bachelor of Technology` joins two bare line breaks; `ABOUT ME` →
      `"A B O U T  M E"`; `deep-\nlink` → `deeplink`), and every span is
      `text[char_start:char_end]` of the original
- [x] the tolerance still **rejects** a quote that is not in the document (a different word, another
      document) with the same fixed sentence → same command: `Web Spiders — Mumbai`, `Kubernetes and
      Helm`, another document, a squeezed quote ending in `Jun 2022`, and — the precision guard — a
      squeezed `ABOUT ME` that would otherwise match inside `ABOUT MEANING`; the first four carry the
      exact sentence
- [x] the **years claim can no longer kill an analysis**. Either the chain resolves the years
      evidence **in code** when the model's quote does not resolve — it looks for the document's own
      span that states the number, because *the code computes and the model explains* — or the
      years claim is excluded into the `warnings` and the scorer degrades deterministically. **The
      golden baseline must not move** either way →
      `docker compose exec -T ai pytest -q tests/chains tests/golden` → **71 passed, 3 skipped**,
      the gate at **1.000** on all six metrics and `verdict: PASS`, `baseline.json` untouched;
      `test_the_years_claim_is_resolved_from_the_document_when_the_quote_does_not_locate` (the
      document's own *"five years of experience"* line becomes the span) and, on the JD side,
      `test_the_overall_years_claim_is_resolved_from_the_jd_when_the_quote_does_not_locate`
- [x] the **repair prompt** names **which** claim failed (the kind, never the document's text) and
      says *character for character*, **including any `+`** → same command:
      `test_the_repair_prompt_asks_for_character_for_character_and_names_the_claim`
      (`The claim that failed: years of experience.`, `character for character`, `'+'`), and the
      retry test asserts the second turn carries both
- [x] the **JD chain** gets the same per-item exclusion: a requirement that cannot be evidenced is
      excluded into the requirements' `warnings`, and it must **not** become a gap and must **not**
      change any existing golden pair's score → same command:
      `test_a_quote_that_is_not_in_the_jd_drops_the_requirement_and_names_it`,
      `test_a_quote_that_does_not_contain_its_claim_drops_the_requirement`,
      `test_a_years_requirement_that_states_another_number_drops_the_item`,
      `test_an_overall_years_requirement_that_states_another_number_is_dropped`; a dropped
      requirement never reaches `requirements.skills`, so the matcher cannot call it a gap; the gate
      is at 1.000 and the baseline is byte-identical
- [x] the whole ai suite is green: `docker compose exec -T ai pytest -q` → all pass, **no new
      skips**, and `docker compose exec -T ai ruff check .` + `ruff format --check .` → clean →
      **`307 passed, 9 skipped`** (299/9 before: +8 tests, the same nine skips),
      `All checks passed!` / `130 files already formatted`
- [x] the api's contract did not change: `docker compose exec -T api pytest -q` → all pass, and
      `git diff --stat` touches **nothing** under `apps/api/` → **`82 passed`**; the diff is under
      `apps/ai/` only
- [x] the **live check**: the manager's own document (a real PDF resume, a wrapped text layer, an
      em dash, `Postgres`/`K8s`/`JS`, a title that looks like a skill, and a skill outside the
      catalogue) completes **five times in a row** with no fatal error →
      `docker compose exec -T ai pytest -q tests/chains/test_profile.py -k live` → **`2 passed`**
      with the key (318 s): the simple document's five runs **and** the resume-shaped fixture's five
      — whose text now carries the manager's shapes (bare line breaks, a letter-spaced heading,
      `5+ years`) — ten consecutive live runs, no fatal error. Both skip without a key. The
      manager's actual PDF is user data and stays in `data/`.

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
- 2026-11-16 s-20261116-1240: claimed. The squeezed comparison (whitespace *presence* + hyphens,
  with a word-edge guard on the folded and squeezed passes); the years claim resolved in code from
  the document's own number line; the JD chain's per-item exclusion including the overall minimum;
  the repair prompt names the claim and asks for character-for-character.

## Report

### 2026-11-16 · worker s-20261116-1240

- **changed**
  - `apps/ai/app/chains/support.py`
    - `resolve_evidence` gained the **squeezed** pass: a comparison form with **whitespace and dashes
      removed** (`_folded(text, drop_separators=True)`), mapped back through the same per-character
      index — so `KIITJul 2017` (a quote that lost the separator at a line break), `ABOUT ME` vs the
      text layer's `A B O U T  M E`, and `deeplink` vs the hyphenated `deep-\nlink` all resolve to
      the **original** span.
    - The **word-edge guard** (`_edges_are_words`) now applies to the folded *and* squeezed passes: a
      match whose original edges sit inside a longer word is refused (`ABOUT ME` is not inside
      `ABOUT MEANING`). Exact and case-insensitive matches are unchanged (they are true substrings).
    - `_DASHES` includes the ASCII hyphen, so the squeezed form can drop it (PDF hyphenation).
    - `find_number_span` + `resolve_years` + `resolve_min_years`: **the code finds the number when
      the model's quote cannot be located** — it searches for the claimed value as a digit or a word
      (`5`, `5+`, `five`), prefers a line that talks about years/experience, and returns that line as
      the evidence (checked to carry the number). Deterministic: first hit in document order.
    - `REPAIR_PROMPT` now names the failed **claim** (a kind, never document text) and asks for a
      quote copied **character for character, including any `+`**; `RetryableFailure` carries
      `claim`; `repair_messages` fills both slots.
    - `exclusion_warning(kind, label)` shared by both chains.
  - `apps/ai/app/chains/profile.py` — the years claim goes through `resolve_years` (model quote →
    code-found span); every strict failure raises `RetryableFailure(..., claim="years of
    experience" | "profile")`. Docstring states the one remaining fatal case.
  - `apps/ai/app/chains/requirements.py` — the same **per-item exclusion** as the CV chain: a skill
    or certification whose claim its quote does not support is dropped into `warnings`; the overall
    **minimum years** (optional in the schema) is dropped the same way, with the documented
    deterministic degradation (the scorer reads no minimum). The chain's generic failures carry
    `claim="job description"`.
  - tests: `test_evidence.py` (+5: the bare line break, the letter-spaced heading, the hyphenation,
    the word-edge refusal, a squeeze with a different word), `test_profile.py` (+2 years cases, the
    live fixture now carries the manager's shapes and runs **five** times),
    `test_requirements.py` (the two raise tests became drop tests, the min-years cases now prove the
    code resolution and the drop), `test_retry.py` (the years failure moved to a number the document
    never states; the repair must name the claim), `test_prompts.py` (the claim and the `+`).
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/chains/test_evidence.py` → **14 passed**;
    `… tests/chains tests/golden` → **71 passed, 3 skipped**; the gate prints the six metrics at
    **1.000** and `verdict: PASS`; `baseline.json` is **not in the diff**.
  - `… ai pytest -q` (keys blanked) → **`307 passed, 9 skipped`**; `… api pytest -q` → **`82
    passed`**; ruff → `All checks passed!` / `130 files already formatted`.
  - **live, with the key**: `… -k live` → **`2 passed, 12 deselected in 318.27s`** — ten
    consecutive live extractions (five on the simple document, five on the resume-shaped one with
    bare line breaks, the letter-spaced heading and `5+ years`), none fatal.
  - `git diff --stat` → under `apps/ai/` only; nothing under `apps/api/`.

- **issues**
  - **One fatal path remains, deliberately and narrowly:** a document that states **no number at
    all** for the years claim (`test_the_years_claim_still_fails_when_the_document_states_no_number`).
    The years value is required by the profile schema, so it cannot be dropped without a schema
    change, and inventing or guessing it would be worse than the error. That is a *document*
    problem ("the document has no text to profile" class), not an item problem — and the tolerant
    locator plus the code search now cover the realistic cases (the manager's own failure among
    them).
  - **The JD's dropped minimum years degrades generously**: `min_years=None` → the scorer sees no
    requirement → `experience_delta = 0` → `experience_fit = 1.0`. It is deterministic and moves no
    golden pair (the fixtures never run the chain), but a reader should know it is the generous
    side. `scoring/**` was not touched, as the brief requires.
  - **A precision bug of my own, caught by the test I wrote for it:** `ABOUT ME` matched inside
    `ABOUT\nMEANING` through the *folded* pass before the word-edge guard existed. The guard now
    covers both transformed passes; exact substrings are untouched.
  - The **base prompts were not changed** (only the repair prompt), so the prompt versions stay
    `p2` — no version churn.
  - The manager's actual PDF is user data and stays in `data/`; the live proof uses a fixture that
    reproduces its shapes. Ten consecutive live runs passed.

- **next:** **T-048** (show the excluded items and the `unmapped` bucket in the report — the
  warnings and the fourth bucket are computed and then dropped from the payload) and **T-049** (the
  loader).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-2330 — T-050 verification — **accepted**

- verdict: **accepted** — every `## Done when` check passes, re-run by the manager, and the live
  check is the decisive one: **five consecutive live extractions of a resume-shaped document, five
  completed, zero failed.**
- checked: the diff line by line, every box re-run, the locator's new passes probed for
  false positives, and the chain run live five times with the outcome of every item counted.

**What passes (re-run by the manager, the real numbers):**

| box | result |
|---|---|
| the locator ignores whitespace **presence** | 14 evidence tests pass. The **squeezed** pass removes whitespace and dashes for comparison and maps the hit back through the same per-character index, so the span still points at the **original** text: a line break with no separator (*"KIITJul 2017"*), a letter-spaced heading (*"A B O U T  M E"* ↔ *"ABOUT ME"*) and a word hyphenated across a line (*"deep-\nlink"*) all resolve |
| the tolerance is still not "accept anything" | a different word, another document, and the case the worker found themselves (*"ABOUT ME"* is **not** inside *"ABOUT MEANING"*) are all rejected — the squeezed pass refuses a hit whose edges sit inside a longer word (`_edges_are_words`) |
| the years claim can no longer kill an analysis | the chain now resolves it **in code**: the model's quote when it holds, otherwise the **document's own line that states the number** (`find_number_span` — a years-ish line wins, then document order, so it is deterministic). A document that states no such number still fails, and that is a document problem, not an item problem ✓ |
| the baseline does not move | `baseline.json` is **not in the diff**; the gate prints the six metrics at **1.000** and `verdict: PASS` ✓ |
| the repair prompt names which claim failed | `RetryableFailure` carries a `claim` — a **kind** (*"profile"*, *"years of experience"*, *"job description"*), never the document's text — and the prompt asks for quotes *"character for character ... including any '+' sign"* ✓ |
| the JD chain gets the same exclusion | a requirement that cannot be evidenced is dropped and named, the quote never echoed; the overall minimum is droppable too, and the scorer treats the years as unknown **deterministically** — the scorer was **not touched** (its `years_required is None → experience_delta = 0.0` path is pre-existing) ✓ |
| the suites | ai **313 passed, 3 skipped** with a key and **307 passed, 9 skipped** without one (no new skip); api **82 passed**; ruff **clean**, `130 files already formatted` ✓ |
| the api's contract did not change | `git diff --stat` touches **nothing** under `apps/api/` or `apps/web/` ✓ |
| the **live check** | the manager's own script, five consecutive runs of the resume-shaped document: **5 completed, 0 failed.** The years claim was cited from the document's own line every time — *"Passionate full-stack and mobile developer with 5+ years of experience"* (the **"5+"** and all) — and the **roles survived** every run, which was the T-047 regression (all five roles dropped) |

**The shape of the fix, as the manager sees it.** The worker's answer to the years claim is the
right one: **the code computes, the model explains** — the chain looks for the number the model
claimed and cites the document's line that states it, instead of guessing or dying. The exclusion
policy now covers **both** chains and **every** item, and the repair prompt says which claim
failed so the retry can actually fix it.

**One note for the record:** the user's own PDF is **gone** — the session was purged and the file
deleted with it (the privacy promise working as designed), so the manager could not re-run that
exact document. The live evidence is the **resume-shaped fixture**, which encodes the document's
exact failure shapes (the wrapped run, the bare line break, the letter-spaced heading, the em
dash, the *"5+ years"*, the title that looks like a skill, the skill outside the catalogue) — five
consecutive runs, five completions, and the worker's own ten consecutive live extractions.

**Accepted.** T-050 is done. The last piece of the user's failure is **T-048** (the excluded
claims and the `unmapped` bucket must reach the page — today they stop at an artefact).
