# T-047 · The chain must survive a real resume

- status: ready
- quest: Q5
- depends: T-024, T-025
- owner: -
- updated: 2026-11-16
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

- [ ] the **quote locator** finds a quote that differs from the document only in **whitespace**
      (a wrapped line) and in **dashes** (em dash vs hyphen) — and the offsets it returns still
      point at the **original** text, not at a normalised copy →
      `docker compose exec -T ai pytest -q tests/chains/test_evidence.py` → the new tests pass
- [ ] a quote that is **not in the document at all** is still rejected with the same fixed
      sentence (*"The model cited evidence that is not in the document."*) — the tolerance must not
      turn into "accept anything" → same command
- [ ] a claim whose text is **not inside its own quote** is **dropped**, recorded in the profile's
      `warnings`, and the extraction **returns a profile** instead of raising →
      `docker compose exec -T ai pytest -q tests/chains/test_profile.py` → the new test passes
      (stub model, **no key needed**)
- [ ] the **repair prompt** tells the model to change the **claim** to match the quote it already
      has, and never to invent a quote → `docker compose exec -T ai pytest -q tests/chains` → the
      new prompt test passes
- [ ] the **profile prompt** and the **requirements prompt** agree: neither asks for
      canonicalisation, both say the name is written as in the document, and the profile prompt says
      a **job title belongs in `roles`, never in `skills`** → same command
- [ ] the **full chain still fails loudly** when the document has no text → same command
- [ ] a **golden pair** with a resume that writes `Postgres` where the JD asks for `PostgreSQL`
      comes out **matched**, and the row names the alias → `docker compose exec -T ai pytest -q
      tests/golden` → passes **with no API key**
- [ ] a **golden pair** whose resume mentions a skill that is **not in the catalogue** comes out as
      **unmapped** — never as a gap and never as excess → same command
- [ ] the **baseline does not move**: every pair that existed before this task has the **same**
      score, band and counts as in `apps/ai/tests/golden/baseline.json` → same command
- [ ] the whole ai suite is green: `docker compose exec -T ai pytest -q` → all pass, **no new
      skips**
- [ ] `docker compose exec -T ai ruff check .` and `docker compose exec -T ai ruff format --check .`
      → clean
- [ ] **the api's contract did not change**: `docker compose exec -T api pytest -q` → all pass, and
      `git diff --stat` touches **nothing** under `apps/api/`
- [ ] **live check (needs a key)**: the chain runs against a **resume-shaped** fixture (wrapped
      lines, an em dash, `Postgres` / `K8s` / `JS`, a job title that looks like a skill, and one
      skill outside the catalogue) and returns a profile whose claims are all inside their quotes →
      `docker compose exec -T ai pytest -q tests/chains/test_profile.py -k live` → passes with a
      key, **skips** without one
- [ ] the manager can re-run the **original reproduction** — the document that produced *"The
      cited evidence does not support the claim."* now completes, and the report shows its skills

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

## Report

## Blocker

## Manager diagnosis

## Manager review
