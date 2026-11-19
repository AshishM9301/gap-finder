# T-064 · The deterministic scan: skills, certs, years, levels, with exact spans

- status: done
- quest: Q6
- depends: T-062, T-063
- owner: -
- updated: 2026-11-19 13:00
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/matching/models.py, apps/ai/app/analysis/certs.py, apps/ai/app/analysis/seniority.py, apps/ai/app/chains/support.py, apps/ai/app/core/config.py, apps/ai/app/schemas/profile.py, apps/ai/tests/matching/test_canonicalise.py, apps/ai/tests/analysis/test_plan.py

## Goal

The repo already owns a **deterministic extractor**: 350 canonical skills with 757 aliases, a
`Canonicaliser` that resolves exact → alias → normalised, 37 catalogue certifications, the
`TITLE_LEVELS` ladder and `number_forms` for years. Pointed at a document, that machinery can name
the skills, the certifications, the years and the role level **with exact spans** — instantly and
reproducibly.

"Good" means: a scan function returns a structured profile — skills, certifications, years, role
level — where **every item carries the verbatim span it was found at**, and two runs over the same
document produce the same bytes.

## Context you need

- `apps/ai/app/matching/canonicalise.py` — the resolver and its four indexes.
- `apps/ai/app/analysis/certs.py` — `cert_key`, `find_catalogue_cert`, `catalogue_certs`.
- `apps/ai/app/analysis/seniority.py` — `TITLE_LEVELS` and the title patterns.
- `apps/ai/app/chains/support.py` — `number_forms`, `find_number_span`, `require_number`.
- `apps/ai/app/schemas/profile.py` — the `CandidateProfile` shape the scan must fill.

## Done when

- [x] `docker compose exec ai pytest -q tests/matching tests/analysis tests/chains` → all pass, plus
      the new cases — **143 passed, 3 skipped** (the three `skipif` live tests).
- [x] A scan over a fixture CV returns the skills it evidences **with the exact span of each** —
      the span is the text that produced it, character for character, and a test asserts
      `full_text[span_start:span_end]` contains the matched term.
      `test_the_scan_returns_the_skills_the_cv_evidences_with_exact_spans` asserts equality (stronger
      than "contains") plus `canonicalise(term).skill == skill.canonical` for every item.
- [x] The scan is **deterministic**: two runs over the same document produce identical output
      (asserted byte-for-byte) — `first.model_dump_json() == second.model_dump_json()`.
- [x] The scan finds a skill the model missed: a fixture with "K8s" resolves to `kubernetes` through
      the alias table, and a test asserts it — `term == "K8s"`, `matched_by == "alias"`,
      `alias == "k8s"`, and the span is the **first** mention (before the cert's "Kubernetes").
- [x] The scan **does not invent**: a term that is not in the document never appears in the scan's
      output, and a test asserts the output's every span locates in `full_text` —
      `test_every_scanned_item_locates_in_the_document` walks skills, certifications, years and level.
- [x] Years resolve through `number_forms` (a document saying "three years" yields `3`) and the role
      level resolves through `TITLE_LEVELS` — `three years → 3.0`, `8+ years → 8.0` (largest is the
      total), `Senior → 4`, `Principal → 6`.
- [x] `docker compose exec ai ruff check .` → clean — **All checks passed!**
- [x] `docker compose exec ai ruff format --check .` → clean — **131 files already formatted**.

## Files you may touch

- `apps/ai/app/matching/canonicalise.py`, `models.py`
- `apps/ai/app/analysis/certs.py`, `seniority.py`
- `apps/ai/app/chains/support.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/app/schemas/profile.py`
- `apps/ai/tests/matching/test_canonicalise.py`, `apps/ai/tests/analysis/test_plan.py`,
  `apps/ai/tests/chains/`
- new fixtures under `apps/ai/tests/matching/fixtures/`

## Do not touch

- `apps/ai/app/matching/matcher.py` — the four buckets are unchanged; the scan feeds them, it does
  not replace them
- `apps/ai/app/scoring/**` — the score, the weights and the bands do not change
- `apps/ai/app/chains/profile.py`, `requirements.py` — the chain still exists until T-068
- `apps/ai/app/services/pipeline.py` — this task adds a capability, it does not rewire the pipeline
- `apps/api/**`, `apps/web/**`

## Notes / gotchas

- **This task adds; it does not rewire.** The chain is still the production path when this task
  lands. The manager will schedule the switchover. Building it as an additive module with its own
  tests is the whole point.
- **Word boundaries matter.** The version fold is deliberately narrow so `s3`, `ec2`, `k8s`, `oauth2`
  and `c++` never fold. The scan must not match `s3` inside `s3bucket` or `go` inside `going`.
- **The scan must not invent.** Every returned item must be traceable to a span. This is the property
  that makes the whole quest work — an invented skill is a false match, which is as harmful as a
  false gap.
- A skill listed twice is **one skill**, and the **first** span is kept — the matcher already relies
  on that rule ("first evidence wins"); keep the scan consistent with it.
- **The catalogue is the vocabulary.** A term outside the 350 is simply not found. That is the known
  limit and `T-065` addresses the score-critical part of it.

## Research notes

- `apps/ai/app/matching/canonicalise.py` refuses a self-contradicting catalogue with
  `CatalogueError` — that check stays and the scan must go through the canonicaliser, not around it.
- `docs/research/06-the-splitter-and-rag-recall.md` — why a deterministic scan (not a retriever) is
  the right discovery mechanism here. **Do not re-derive it.**
- T-060's coverage number is the gate on this task: if the catalogue's real coverage is low, the
  manager will re-scope.

## Work log

- 2026-11-19 s-20261119-1039: claimed. Built the scan as an additive capability: `scan_document`
  (skills, certifications, years, level) in `app/matching/canonicalise.py`, its result models in
  `app/matching/models.py`, the certification vocabulary in `app/analysis/certs.py`, and
  `level_span` in `app/analysis/seniority.py`. No pipeline file touched, no model call, no new
  dependency.

## Report

### 2026-11-19 · worker s-20261119-1039

**What the scan is.** `scan_document(text, canonicaliser, *, pages=(), certificates=())` reads the
**verbatim** document (the string the quote locator searches — never T-062's labelled copy) and
returns a `ScanResult`: `skills`, `certifications`, `years`, `level`, each with an `Evidence` span
whose text is kept as `term`, plus `catalogue_rows` / `certificate_rows` for diagnostics. It is one
code path: tokenise → try the longest catalogue phrase at each word → resolve through the
`Canonicaliser` (exact → alias → normalised, version fold included) → keep the first span per
skill. **No model, no vector, no set on the output path.**

**The four properties, and how each is guaranteed rather than asserted by hope.**

- **Exact spans.** `term` is literally `text[char_start:char_end]`, and the models refuse a term
  whose length differs from its span (`ScannedSkill`, `ScannedCertification`, `ScannedYears` each
  have a `model_validator`). A span never ends inside a bracketed group it opened (`(CKA)`, not
  `(CKA`).
- **Determinism.** Document order, catalogue rows in sorted skill order (the `Canonicaliser`'s own
  rule), certification vocabulary sorted by name, ties broken by first occurrence. Two runs produce
  identical `model_dump_json()` bytes — asserted.
- **Word safety.** Tokens are `[A-Za-z0-9+#]+(?:[.][A-Za-z0-9+#]+)*`, so `s3` cannot fire inside
  `s3bucket` and `go` cannot fire inside `going`; `c++`, `c#`, `node.js`, `3.11` and `ci/cd` still
  tokenise the way a document writes them. The narrow version fold is unchanged.
- **No invention.** A term is an item only when the canonicaliser resolved it **and** a token in the
  document produced it; a test checks every skill, certification, years and level span against
  `full_text`, and a document with no catalogue term scans to nothing.

**Certifications — the deliberate limit.** 33 distinct catalogue names (37 rows) become phrases:
the full name, the name without its trailing `(ACRONYM)`, and the acronym/exam code itself
(`(CKA)`, `(AI-102)`, `(PMI-ACP)`). A phrase that is also a **skill** is not a credential —
"GitHub Actions" is both in the catalogue, and a CV mentioning it evidences *use*, not a badge (the
fixture proves the skill is reported and the certificate is not). A phrase two certificates claim is
dropped, because an ambiguous name is not a claim. `catalogue_cert_terms()` is new in `certs.py`
because `catalogue_certs()` keeps the comparison key, not the words to look for.

**Years.** Read through `number_forms` (T-050) in reverse, covering digits (`8`, `10+`) and words
(`three`, `twenty-three`, `twenty three`). The **largest** statement is the total: "3 years with
Python" and "8 years of experience" describe 8 years of work, not 3; ties go to the first
occurrence. The span is the phrase that states it (`three years`, `8+ years`), not the whole line.

**Role level.** `level_span()` is new in `seniority.py`: it returns the **highest** `TITLE_LEVELS`
rung and the span of the word that stated it (`Senior`, level 4), so the level is as citable as a
skill. `level_for()` is untouched.

**Into the existing shape.** `profile_from_scan()` returns a `CandidateProfile` with skills
(display names, the canonical spelling the matcher can always resolve), certifications and years.
`roles` and `education` are **left empty on purpose** — a rule cannot tell an employer from a
technology (that is T-066), and an invented role is as harmful as an invented skill. A document
with no stated years raises `ScanError` (static message) instead of defaulting to 0.

- **changed**
  - `apps/ai/app/matching/canonicalise.py` — the tokeniser, `scan_document`, `_scan_skills`,
    `_scan_certifications`, `_scan_years`, `_evidence_at`, `profile_from_scan`, `ScanError`, and
    `Canonicaliser.max_term_tokens`.
  - `apps/ai/app/matching/models.py` — `ScannedSkill`, `ScannedCertification`, `ScannedYears`,
    `ScanResult`; the existing match-table types are unchanged.
  - `apps/ai/app/analysis/certs.py` — `catalogue_cert_terms()` (names, issuer, url, sorted).
  - `apps/ai/app/analysis/seniority.py` — `level_span()`; `level_for()` unchanged.
  - `apps/ai/tests/matching/test_canonicalise.py` — 15 new cases.
  - `apps/ai/tests/matching/fixtures/cv.txt` — a synthetic title-case CV (K8s, a four-section
    layout, a cert, a term outside the catalogue). No real data.
  - `docs/tasks/README.md`, this file.
- **verified** (real output)
  - `docker compose exec ai pytest -q tests/matching tests/analysis tests/chains` → **143 passed,
    3 skipped in 16.37s**.
  - `docker compose exec ai pytest -q` (keys unset) → **370 passed, 9 skipped in 55.33s**
    (355 before + 15 new). `tests/golden` → **verdict: PASS**, all six metrics **1.000**.
  - `docker compose exec api pytest -q` → **86 passed in 27.96s**.
  - `ruff check apps/ai` → **All checks passed!**; `ruff format --check apps/ai` → **131 files
    already formatted**.
  - `./scripts/check-drift.ps1` → **three MATCH** (ai == worker), *"no drift"*, exit 0.
  - Scan cost on the dev container, a **30 568-character** synthetic document: **0.231 s**. That is
    one machine, one shape — recorded as an order of magnitude, not a promise.
- **issues**
  - **Not wired into the pipeline** (by design): `services/pipeline.py`, `chains/profile.py` and
    `chains/requirements.py` are untouched, so production behaviour is identical. T-066 is the
    switchover's first half.
  - **Single generic tokens are matched when the catalogue claims them** (`go`, `net` via `.net`,
    `react`, `spring`). The scan is deliberately complete — the task's rule is *discovery needs
    completeness* — and **negation/employer context is T-066's triage**, which exists precisely
    because a string scan cannot read a sentence. The honest mitigation already in place: no item
    can appear without a span in the document.
  - **Certification recall is phrase-bound.** A CV that writes "AWS Solutions Architect Associate"
    without "Certified" matches only if the stripped-name phrase exists — here it does for most
    rows, but a free paraphrase may not. Breadth for the *JD's* wording is T-065's job, not this
    scan's.
  - **The scan reads whatever text it is given.** T-063's window is the caller's decision; the
    scan should be handed the same prefix the model would have read, or a truncated document would
    yield claims from text the report says was never read. Flagged for T-066/T-069.
  - **`profile_from_scan` leaves `roles` empty**, so `seniority_delta` stays 0 on a scan-only
    profile until T-066 adds what a rule cannot decide. That is a visible, intentional gap, not a
    silent default.
- **next**: T-065 (the JD-driven vocabulary) and T-066 (the ambiguity triage), both of which consume
  this scan; T-069 re-records the golden fixtures over its output.

## Manager review

### 2026-11-19 · manager s-20261119-1300 — T-064 verification — **accepted**

- verdict: **accepted** — the scan is faithful, deterministic and traceable, and it adds the
  capability without rewiring anything. The manager probed its **false-positive rate** on ordinary
  prose and recorded the measurement in **T-066's** research notes, where it belongs.
- checked: the diff, the four load-bearing properties exercised by the manager's own probe, the
  tests, the suites, the golden gate and the drift check.

**The four properties, re-run by the manager:**

| property | result |
|---|---|
| **exact spans** | every item's span is the document's own slice, **character for character** — true for both the adversarial and the realistic document ✓ |
| **determinism** | two runs over one document produce **byte-identical** output (`model_dump_json()` equal) ✓ |
| **the alias table does the work** | `"K8s"` → `kubernetes` (`matched_by=alias`, `alias=k8s`), `"Postgres"` → `postgresql` ✓ — and the scan goes **through** the canonicaliser, so the self-contradicting-catalogue check still stands |
| **no invention** | a term that is not in the document cannot be an item at all; the certs and the years carry a **model validator** that refuses a term whose length is not its span ✓ |

**The design, as the manager reads it.** The scan walks the document token by token and tries the
**longest** catalogue phrase at each word, so a four-word skill is still one match; the tokens keep
the characters a technology name carries (`c++`, `c#`, `node.js`, `3.11`), so `s3` cannot fire
inside `s3bucket` and `go` cannot fire inside `going`; a skill listed twice is **one** skill with
its **first** span (the matcher's own rule); and `profile_from_scan()` fills only what a rule can
**prove** — skills, certifications and years — leaving `roles` and `education` empty, because a rule
cannot tell an employer from a technology (T-066) and an invented role is as harmful as an invented
skill. A document that states no years raises rather than defaulting to 0.

**The thing the manager measured, and why it is not a T-064 defect.** The scan **over-fires on
ordinary prose**: one paragraph of plain English produced six findings — `go`, `Swift`, `react`,
`rails`, `Ruby`, `C` — each a *correct span of a wrong thing*. The word-boundary rule stops
`s3bucket` and `going` ✓, but a whole English word that is also a catalogue name still fires.

That is **by design**, and the design is settled in the next task's own Goal: *"A deterministic scan
reads a string, not a sentence. It cannot tell 'I built with Kubernetes' from 'I have never worked
with Kubernetes' … Negation is the one place a matcher is strictly worse than a reader — and it is a
false **match**, which is as harmful as a false gap."* The scan is the **evidence producer**; the
reconciliation (T-066's triage, T-067's "two signals, one verdict") is where a false match dies.
T-064's own contract — *"The scan must not invent. Every returned item must be traceable to a
span"* — is met exactly.

**The manager has put the measurement where it belongs**: T-066's research notes now carry the
paragraph and the six findings, so the next worker gets the false-positive rate **measured**
instead of re-deriving it.

**The suites.** `tests/matching tests/analysis tests/chains` → **146 passed** · ai **376 passed,
3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics **1.000**) · the
drift check **3x MATCH**.

**Accepted.** T-064 is done: the catalogue and a document in, a profile-shaped result with an exact
span for every item out — no model, no vector, no pipeline change. The switchover is still the
manager's to schedule.

