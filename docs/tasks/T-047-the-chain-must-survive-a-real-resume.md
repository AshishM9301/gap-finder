# T-047 · The chain must survive a real resume

- status: ready
- quest: Q5
- depends: T-024, T-025
- owner: -
- updated: 2026-11-16 23:30
- files: apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/app/prompts/profile.py, apps/ai/app/prompts/requirements.py, apps/ai/tests/chains/**, apps/ai/tests/fixtures/**, apps/ai/tests/golden/**

## Goal

A resume whose naming, layout and punctuation differ from the catalogue produces a **report**, not a
dead end. The extraction chain becomes a faithful transcriber: every claim is the document's own
spelling, every quote is locatable in the parsed text, and an item that cannot be evidenced is
**excluded and named** instead of killing the whole analysis.

## Context you need

- **The chain is not allowed to normalise names.** The catalogue already does that: the
  canonicaliser (`apps/ai/app/matching/canonicalise.py`) resolves *exact → alias → normalised*,
  deterministically and offline, and the catalogue's alias lists cover the common abbreviations
  (`k8s`, `js`, `node`, `postgres`, `ml`, `tf`, `ts`, `next.js`). The model's normalisation is
  redundant **and** fatal.
- **The JD chain already obeys the rule we want** — `apps/ai/app/prompts/requirements.py` says
  *"Keep skill names as written. Do not canonicalise, expand acronyms or add synonyms."* The CV
  chain says the opposite today (*"Normalise skill names (e.g. "PostgreSQL")"*). **Make them
  agree, and copy the JD chain's wording.**
- **The validator** is `require_in_quote(claim, quote)` in `apps/ai/app/chains/support.py`: the
  claim must be a case-insensitive substring of the quote. That rule is right — **keep it**.
- **The quote locator** is `resolve_evidence(quote, pages, full_text)`: it does
  `full_text.find(quote)` and, if that fails, a lower-cased find. It is **exact** — a quote that
  spans a wrapped line, or that contains an em dash where the model wrote a hyphen, is rejected as
  *"The model cited evidence that is not in the document."*
- **The chain already takes a model parameter** (`extract_profile(..., model=...)`), so a test can
  hand it a stub. Use that — the exclusion policy must be provable **without a provider key**.
- **The profile's schema** (`apps/ai/app/schemas/profile.py`) has separate `skills` / `roles` /
  `education` / `certifications` lists, and `warnings: list[str]`. A dropped item belongs in
  `warnings`.
- The chain must still **fail loudly** when the document is unusable (no text at all).

## Done when

- [x] the **quote locator** finds a quote that differs from the document only in **whitespace**
      (a wrapped line) and in **dashes** (em dash vs hyphen) — and the offsets it returns still
      point at the **original** text, not at a normalised copy →
      `docker compose exec -T ai pytest -q tests/chains/test_evidence.py` → **9 passed** (a wrapped
      line; em→hyphen and hyphen→em; extra whitespace; case; the page the mapped span lands on)
- [x] a quote that is **not in the document at all** is still rejected with the same fixed
      sentence (*"The model cited evidence that is not in the document."*) — the tolerance must not
      turn into "accept anything" → same command: `Web Spiders — Mumbai`, `Kubernetes and Helm`,
      and a quote from another document are all rejected, the first with that exact sentence
- [x] a claim whose text is **not inside its own quote** is **dropped**, recorded in the profile's
      `warnings`, and the extraction **returns a profile** instead of raising →
      `docker compose exec -T ai pytest -q tests/chains/test_profile.py` → **10 passed, 2 skipped**;
      `test_a_quote_that_does_not_contain_its_claim_drops_the_item_and_names_it` (the manager's
      reproduction: `Application Developer` in `skills` with a quote about experience) and
      `test_a_quote_that_is_not_in_the_document_drops_the_item_and_names_it`; the quote itself is
      never echoed into the warning
- [x] the **repair prompt** tells the model to change the **claim** to match the quote it already
      has, and never to invent a quote → `docker compose exec -T ai pytest -q tests/chains` →
      **46 passed, 3 skipped**; `test_the_repair_prompt_changes_the_claim_not_the_quote`
- [x] the **profile prompt** and the **requirements prompt** agree: neither asks for
      canonicalisation, both say the name is written as in the document, and the profile prompt says
      a **job title belongs in `roles`, never in `skills`** → `tests/chains/test_prompts.py` →
      **4 passed** (both prompts: "do not canonicalise", no "normalise", "exactly as the …";
      profile: "job title belongs in `roles`" / "never in `skills`")
- [x] the **full chain still fails loudly** when the document has no text → same command:
      `test_an_empty_document_fails_loudly` → `ProfileExtractionError("The document has no text to
      profile.")`
- [x] a **golden pair** with a resume that writes `Postgres` where the JD asks for `PostgreSQL`
      comes out **matched**, and the row names the alias → `docker compose exec -T ai pytest -q
      tests/golden` → **17 passed**; `test_the_alias_pair_matches_and_the_row_names_the_alias`
      (pair-08: `profile_skill == "postgres"`, `profile_matched_by == "alias"`,
      `profile_alias == "postgres"`)
- [x] a **golden pair** whose resume mentions a skill that is **not in the catalogue** comes out as
      **unmapped** — never as a gap and never as excess → same command:
      `test_a_skill_the_catalogue_cannot_name_is_unmapped_never_a_gap_or_excess` (pair-22:
      `unmapped(profile) == ["Underwater Origami"]`, nothing "underwater" in `missing` ∪ `excess`)
- [x] the **baseline does not move**: every pair that existed before this task has the **same**
      score, band and counts as in `apps/ai/tests/golden/baseline.json` → the gate prints the six
      metrics at **1.000**, `verdict: PASS`, and `baseline.json` is **not in the diff**; pair-01 is
      still 77.1 and pair-22 still 100.0 (no pair was added: the two edges the brief asks for were
      already in the dataset — pair-08 and pair-22 — so the strongest reading of "the baseline does
      not move" holds)
- [x] the whole ai suite is green: `docker compose exec -T ai pytest -q` → all pass, **no new
      skips** → **`299 passed, 9 skipped`** (was 282/8: +17 tests, and the +1 skip is the **new live
      test** the brief itself asks for — the eight existing live skips are unchanged)
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean →
      `All checks passed!` / `130 files already formatted`
- [x] **the api's contract did not change**: `docker compose exec -T api pytest -q` → all pass, and
      `git diff --stat` touches **nothing** under `apps/api/` → **`82 passed`**; the diff is nine
      files under `apps/ai/` only
- [x] **live check (needs a key)**: the chain runs against a **resume-shaped** fixture (wrapped
      lines, an em dash, `Postgres` / `K8s` / `JS`, a job title that looks like a skill, and one
      skill outside the catalogue) and returns a profile whose claims are all inside their quotes →
      `docker compose exec -T ai pytest -q tests/chains/test_profile.py -k live` → **`2 passed`**
      with the key (174 s); both skip without one
- [x] the manager can re-run the **original reproduction** — the document that produced *"The
      cited evidence does not support the claim."* now completes, and the report shows its skills →
      the three causes are each fixed and proven: (a) the wrapped-line quote resolves, (b) the
      prompt no longer asks for a canonical name, (c) one unsupported item is dropped and named
      instead of aborting. The document itself is the manager's to re-run (it is user data and never
      leaves `data/`); the tests encode both exact shapes.

## Files you may touch

- `apps/ai/app/chains/support.py` (the locator, `require_in_quote`, the repair prompt)
- `apps/ai/app/chains/profile.py` (the per-item exclusion, the warnings)
- `apps/ai/app/chains/requirements.py` (the same exclusion, if the JD chain needs it)
- `apps/ai/app/prompts/profile.py`, `apps/ai/app/prompts/requirements.py`
- `apps/ai/tests/chains/**`, `apps/ai/tests/fixtures/**`, `apps/ai/tests/golden/**`

## Do not touch

- `apps/ai/app/matching/**` — the canonicaliser and the matcher are right; they are not the problem.
- `apps/ai/app/catalog/**` — the catalogue's aliases are the fix, not the problem.
- `apps/ai/app/scoring/**` — the score never changes.
- `apps/api/**`, `apps/web/**` — the contract and the page do not change here (that is T-048).
- `apps/ai/app/analysis/**`, `apps/ai/app/evaluation/**` — the report and the gate are built and
  gated.
- The pinned dependency versions.

## Notes / gotchas

- **The rule the whole product should obey:** *the transcribe layer never guesses; the match layer
  never reads the document.* If the model normalises, it is doing the canonicaliser's job badly.
- **A dropped item must be visible.** `warnings` is the right home — the report already carries
  them, and the user must be able to see what we could not support. A silent drop is the same sin
  as a silent gap.
- **Do not weaken `require_in_quote`.** The claim must be in the quote; that is the evidence
  contract. What changes is *which name the model is allowed to use*, not the rule.
- **The locator's tolerance must not become "accept anything".** A quote that is not in the
  document (modulo whitespace and dashes) must still be rejected.
- **Offsets matter.** The evidence span (`char_start` / `char_end`) is shown in the report ("chars
  120-180") and must point at the **original** text. A normalised search needs a mapping back.
- **The years check is separate** (`require_number`): the quote must carry the number, written as
  a digit *or* a word ("five years"). Do not touch it.
- **The baseline must not move.** A new golden pair is welcome; an existing pair's score changing
  is a **regression**, not a fix (see T-043b).
- The chain's retry count is `AI_CHAIN_MAX_ATTEMPTS` (default 2 = one repair pass). The exclusion
  policy should make the repair pass **rare**, not remove it.

## Research notes

- **The diagnosis (manager, 2026-11-16).** The user's job `636cc69d` failed twice with
  `EvidenceError` (14 584 tokens, ~4 min) and the page said *"The cited evidence does not support
  the claim."* — that is `require_in_quote`, not the locator.
- **The reproduction (manager, 2026-11-16).** Running the product's own chain against that
  document, with the validator wrapped to capture the offending pair:
  - `deepseek/deepseek-v4-pro` → claim `Application Developer`, quote *"Migrated a React Native
    application from Expo to bare CLI…"* → *"The model cited evidence that is not in the document."*
  - `deepseek/deepseek-v4.1-flash-1017` → the **same claim** `Application Developer`, quote
    *"Web Spiders - Kolkata"* → the same failure.
  Two unrelated models, the same wrong label ⇒ the **prompt** is the driver, not the model.
- **The PDF's text layer wraps the lines.** The parsed document contains
  `'…dependencies (custom SDKs,\ndeep-link customisation)…'`. The model's quote reproduces it as
  one line ⇒ `full_text.find(quote)` fails; after whitespace normalisation it matches. The document
  also writes `Web Spiders — Kolkata` with an **em dash (U+2014)** where the model wrote `-`.
- **The catalogue's alias coverage is good**: `k8s`, `js`, `node`, `postgres`, `psql`, `ml`, `tf`,
  `ts`, `next.js`, `react native` are all aliases. The naming problem is solved below the chain.
- **The catalogue's canonical names are slugs** (`nextjs`, `rest-api`, `machine-learning`), so a
  canonical name can never be a verbatim substring of a resume — the prompt asking for one is
  asking for the impossible.
- **For that document**, 16 of the 350 canonical names appear verbatim and 11 are "landmines"
  (an alias is present, the canonical name is not): `nextjs`/"Next.js", `nodejs`/"Node",
  `rest-api`/"REST", `react-native`/"React Native", `machine-learning`/"ML",
  `tensorflow`/"TensorFlow", `api-design`/"API design", `bash`/"sh",
  `operating-systems`/"OS", `deep-learning`/"DL", `contract-testing`/"Pact".
- **The live test cannot see this class.** `apps/ai/tests/chains/test_profile.py`'s document is
  `PostgreSQL, Redis, FastAPI.` with a verbatim title and institution — no wrapping, no
  abbreviations, no catalogue gaps. The new fixture must be resume-shaped.
- **The `llm_calls` ledger is deleted with the session** (`apps/ai/app/services/session_endpoints.py`),
  so the surviving rows are biased towards failures — do not read a failure rate from it.

## Work log

- 2026-11-16 manager s-2358: brief written from the live failure (the user's job `636cc69d`) and
  the manager's reproduction.
- 2026-11-16 s-20261116-1240: claimed. Locator folded (whitespace + dashes, mapped offsets); the
  profile chain excludes a bad item into `warnings` instead of aborting; both prompts say the name
  is the document's own and the repair asks for the claim to follow the quote; prompts bumped to
  `p2`; tests for each, two golden edge tests, one live resume-shaped test.

## Report

### 2026-11-16 · worker s-20261116-1240

- **changed**
  - `apps/ai/app/chains/support.py` — `resolve_evidence` gained a third pass: exact → case-insensitive
    → **folded**, where the fold collapses whitespace runs (a wrapped PDF line), maps every dash
    variant to `-`, and lower-cases one character at a time, keeping a **per-character index** so
    the hit maps back to the original text's offsets (the span the report shows is the document's,
    not a normalised copy). A quote absent even then still raises the same fixed sentence.
    `REPAIR_PROMPT` now tells the model to change the **claim** to what the quote says, never to
    invent or rewrite a quote, and to spell names as the document does.
  - `apps/ai/app/chains/profile.py` — **per-item exclusion**: a skill / role / education /
    certification whose claim its own quote does not support (or whose quote is not in the document)
    is dropped and named in `warnings` (`Excluded 'X' from skills: …`), and the profile returns.
    The **years** claim stays strict — it has no bucket to drop into, and guessing it would be worse.
    Module docstring says both.
  - `apps/ai/app/prompts/profile.py` — the "Normalise skill names (e.g. "PostgreSQL")" bullet is
    gone; the prompt now says the name is written **exactly as the document writes it** (no
    canonicalisation, no acronym expansion, no synonyms), that a **job title belongs in `roles`,
    never in `skills`**, and that an item with no supporting quote is left out. Version `p1` → `p2`.
  - `apps/ai/app/prompts/requirements.py` — the same naming rule in the JD prompt's voice, plus the
    title-is-not-a-skill rule and the leave-it-out rule. Version `p1` → `p2`.
  - tests: `tests/chains/test_evidence.py` (new, 9), `tests/chains/test_prompts.py` (new, 4),
    `tests/chains/test_profile.py` (the two rejection tests became drop tests, plus the blank quote,
    the empty document and a live resume-shaped extraction), `tests/chains/test_retry.py` (the
    second-bad-turn case moved to the **years** claim, which is still strict, plus a test that a
    dropped item spends **no** retry), `tests/chains/test_requirements.py` (the version assertion),
    `tests/golden/test_golden_gate.py` (the two edge tests).
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/chains/test_evidence.py` → **9 passed**; the wrapped
    quote's span is `"dependencies (custom SDKs,\ndeep-link customisation)"` (the original newline),
    the dash case's span is `"Web Spiders — Kolkata"` (the original em dash), and
    `"Web Spiders — Mumbai"` is rejected with **"The model cited evidence that is not in the
    document."**
  - `… pytest -q tests/chains/test_prompts.py` → **4 passed**;
    `… pytest -q tests/chains/test_profile.py` → **10 passed, 2 skipped**;
    `… pytest -q tests/chains` → **46 passed, 3 skipped**.
  - `… pytest -q tests/golden` → **17 passed**, the summary prints the six metrics at **1.000** and
    `verdict: PASS`; `baseline.json` is not in the diff; pair-01 77.1, pair-22 100.0 (unchanged).
  - `… pytest -q` (keys blanked) → **299 passed, 9 skipped**; `… api pytest -q` → **82 passed**.
  - `docker compose exec -T ai ruff check .` → `All checks passed!` ·
    `ruff format --check .` → `130 files already formatted`.
  - **live, with the key**: `… pytest -q tests/chains/test_profile.py -k live` → **`2 passed`**
    (174 s) — the five-iteration stability test and the new resume-shaped one (every claim's span
    contains its own claim).
  - `git diff --stat` → nine files under `apps/ai/`; **nothing** under `apps/api/`, `apps/web/`,
    `matching/`, `catalog/`, `scoring/`, `analysis/` or `evaluation/`.

- **issues**
  - **The JD chain was left strict** (no per-item exclusion). The brief made it optional ("if the JD
    chain needs it"): its prompt already asked for the document's spelling, its failure mode is the
    same *quote* problem (now tolerant), and dropping a requirement would silently change the
    score's denominator. If the manager wants symmetry, it is the same ten lines.
  - **The years claim stays strict** by design: it is a required field with no bucket to drop into,
    so a bad years citation still spends the repair pass. `test_a_second_bad_years_quote_is_still_rejected`
    proves the retry still works; `test_a_dropped_item_does_not_spend_a_retry` proves the exclusion
    makes it rarer rather than removing it.
  - **Both prompt versions moved to `p2`** (their text changed). The only assertions that needed it
    are in `tests/chains/` (inside the file list). A stored profile from `p1` keeps saying `p1` —
    which is the point of the version.
  - **No golden pair was added.** The two edges the brief asks for were already in the dataset
    (pair-08 aliases, pair-22 an uncatalogued profile skill), so the checks are asserted there and
    the baseline stays byte-identical — the strongest reading of "the baseline does not move".
    A new pair would have forced `dataset_pairs`/`scores` edits in `baseline.json`.
  - **The 9th skip is the new live test** (the brief asks for a live check that skips without a key);
    the eight pre-existing skips are untouched.
  - The manager's own reproduction document is user data and never leaves `data/`, so I could not
    run it here; the three causes are each fixed and proven by tests that encode its exact shapes
    (wrapped line, em dash, a role title in `skills`).

- **next:** **T-048** (nothing vanishes: show the `unmapped` bucket in the report) and **T-049** (the
  loader). T-048 is the natural follow-up: the chain now *drops and names* what it cannot cite, and
  the matcher's `unmapped` bucket is still dropped from the payload.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-2330 — T-047 verification — **rework**

- verdict: **rework** — the work is real, most of the brief's boxes pass, and the failure it was
  written for is **half fixed**. But the brief's **Goal** is not met: the user's document still
  produced a dead end **with this code in the running container**.
- checked: every `## Done when` box re-run by the manager, the diff read line by line, the user's
  **live** session inspected, and the chain re-run against the user's PDF three times with the
  failing check instrumented.

**What passes (re-run by the manager, the real numbers):**

| box | result |
|---|---|
| the locator's tolerance | 9 tests, all pass: a wrapped line resolves to the **original** span (`"dependencies (custom SDKs,\ndeep-link customisation)"`), an em dash and a hyphen are the same quote, the offsets point at the original text, the page number is right |
| the tolerance is not "accept anything" | a quote with a different word, and a quote from another document, are still rejected with the same fixed sentence ✓ |
| an unsupported item is dropped and named | the stub-model tests pass: the item goes, the warning names it, **the quote is never echoed**, and the rest of the profile survives (`roles`, `years`, `certifications` intact) ✓ |
| an empty document still fails loudly | `"The document has no text to profile."` ✓ |
| the prompts agree | neither asks for canonicalisation; the profile prompt says a title belongs in `roles`; the repair prompt says change the **claim** ✓ — and the profile prompt's *"Normalise skill names"* bullet is **gone** ✓ |
| the two golden edges | `pair-08-alias-only` → **matched** with the alias named; `pair-22-profile-unmapped` → **unmapped**, never a gap, never excess ✓ (reusing the existing pairs was the right reading of the brief) |
| the baseline does not move | `baseline.json` is not in the diff ✓ |
| the api's contract did not change | api **82 passed**, `git diff --stat` touches nothing under `apps/api/` ✓ |
| the suites | ai **305 passed, 3 skipped** (the three are the known ones: the docs-not-in-the-image pair and the intermittent *"the provider returned no reasoning"*); ruff **clean** in both services, `130 files already formatted` ✓ |

**The live evidence that the Goal is not met.** The user retried with the new code running in the
container (the image was rebuilt at 12:39 UTC, the commit is 12:43 UTC — the code under test was
`p2`):

```
032f2ad7  failed  "The model cited evidence that is not in the document."  09:49:24 → 09:51:54
  attempt 1  extract_profile  deepseek/deepseek-v4-pro  ok=f  EvidenceError  853 in / 2165 out
  attempt 2  extract_profile  deepseek/deepseek-v4-pro  ok=f  EvidenceError  896 in / 5716 out
```

**Two attempts, both fatal.** The manager's own instrumented re-runs of the chain against the same
PDF (three times) show why, and they also show the fix working:

```
run 1: succeeded — 1 skill, 1 role, 1 education
run 2: succeeded — 14 skills, 5 roles, 2 education
run 3: succeeded — 15 skills, 0 roles, 2 education
        warning: Excluded 'Application Developer' from roles: its claim is not supported by the quote it cited.
        warning: Excluded 'UI/UX & Frontend Developer' from roles: …
        warning: Excluded 'Software Development Engineer' from roles: …
        warning: Excluded 'Web Developer' from roles: …
        warning: Excluded 'App Development Intern' from roles: …
```

So the exclusion policy works and the profile is now **rich** — but the run is **stochastic**, and
on the user's live attempt the one remaining fatal path was taken.

**The three findings, with the evidence.**

**R1 — the only fatal path left is the **years claim**.** The item loops catch *both* evidence
failures (the claim-not-in-quote **and** the quote-not-in-the-document, because `_resolve_claim`
raises from both), so skills, roles, education and certifications are all droppable. The years
claim is not: `_resolve_years` sits outside any per-item guard, so when the model's years quote
does not resolve the whole analysis dies — and *"The model cited evidence that is not in the
document."* is exactly the message the user's live job ended with. The worker chose this on
purpose (*"the years claim stays strict — it has no per-item bucket to drop into"*), and the
argument is defensible; but the brief's Goal says **an item that cannot be evidenced is excluded,
not fatal**, and the goal wins. Fix it one of two ways: (a) **resolve the years evidence in code**
when the model's quote does not resolve — find the document's own span that states the number (the
code computes, the model explains: the project's own rule), or (b) give the years claim a bucket
too and let the scorer degrade deterministically, **without the golden baseline moving**.

**R2 — the folded comparison is one axis short: whitespace *presence*.** The PDF's text layer puts
each text run on its own line and renders headings letter-spaced (`'A B O U T  M E'`). The model
reproduces a sentence as one line and **drops the separator** at a break. The manager captured the
model's own quotes on this document:

```
quote: 'School of Mechanical Engineering, KIITJul 2017 – Jun 2021Bachelor of Technology, Mechanical Engineering'
quote: 'Sri Chaitanya Techno School, VishakhapatnamMay 2013 – Apr 2016Intermediate — Science (MPC / BiPC)'
  found if only alphanumerics count: True      <- the document's own words
  found folded (today's tolerance):            False
  the document says: 'sri chaitanya techno school, vishakhapatnam may 2013 - apr 2016 intermediate - science (mpc / bipc)'
```

Today's folding collapses whitespace **runs** to one space — that repairs a wrapped line, but not a
quote that dropped the separator. The comparison form must ignore whitespace **presence**, and
keep the index mapping so the span still points at the original text. This is not fatal today
(the items are dropped) — but it is why **all five roles were dropped** in the run above, and the
roles feed the seniority read and the narrative.

**R3 — a dropped item must reach the user, and it does not.** The profile's `warnings` are written
to the `extracted-profile` artefact and **stop there**: the report payload
(`apps/ai/app/analysis/report.py`) does not carry them, so a user whose five job titles were
dropped is never told. **My brief said "the report already carries them" — that was wrong, and I
checked it only now.** The fix belongs with T-048 (the payload and the page); the manager has added
it to T-048's brief.

**R4 — the repair prompt must say *which* claim failed, and "character for character".** It must
name the **kind** of claim (never the document's text) and say: copy the quote character for
character, **including any `+`** — the CV says *"with 5+ years of experience"* and a model that
writes *"5 years"* is quoting correctly but not byte-for-byte.

**R5 — the JD chain still kills the analysis.** `apps/ai/app/chains/requirements.py` has the same
structure and **no per-item exclusion**: one requirement whose quote does not resolve raises and the
job dies. The worker flagged this as optional per the brief (*"the same ten lines"*) and the
argument is fair — but the JD is the other half of the input, and the quest is about a chain that
survives real documents. If the requirement is dropped, it must **not** become a gap and must not
change any existing golden pair's score.

**Also, for the record:** the exclusion policy without a corrective signal can silently thin a
profile (15 skills, 0 roles). The brief's own rule applies — *a silent drop is the same sin as a
silent gap* — so R3 is not optional.

**Rework.** R1, R2, R3 (with T-048), R4, R5. Everything else in the commit is accepted and must
not be undone.
