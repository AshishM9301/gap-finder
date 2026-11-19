# T-062 · Section detection and labels

- status: done
- quest: Q6
- depends: T-061
- owner: -
- updated: 2026-11-19 12:00
- files: apps/ai/app/retrieval/chunking.py, apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/app/parsers/base.py, apps/ai/app/core/config.py, apps/ai/tests/retrieval/test_chunking.py, apps/ai/tests/parsers/test_parsers.py, apps/ai/tests/chains/test_profile.py, apps/ai/tests/chains/test_requirements.py

## Goal

Today the model reads a **flat 12 000-character blob** and has to *infer* where it is: that "Senior
Backend Engineer" is a job title and "Kubernetes" is a skill, that "B.Tech in Mechanical" is a
degree. The T-047 failure — a job title quoted as a skill — is exactly this inference going wrong.

"Good" means: the parser detects the document's **sections** ("Experience", "Education", "Skills") and
labels them, so the code and the model both know which part of the document they are looking at.

## Context you need

- `apps/ai/app/retrieval/chunking.py` — `_looks_like_heading` (the ≥80 % uppercase heuristic that
  misses "Experience") and `_section_for` (which searches only **within the page**).
- `apps/ai/app/chains/support.py` — `pages_from_documents` builds the text, and since T-063 the text
  the model reads is `read_window(full_text, limit)` (a section-aligned prefix). The labels are
  applied to **that** string; `pages`/`full_text` stay the verbatim document.
- `apps/ai/app/parsers/base.py` — where the page metadata is created.
- `docs/tasks/T-047-the-chain-must-survive-a-real-resume.md` — the failure this fixes.

## Done when

- [x] `docker compose exec ai pytest -q tests/retrieval tests/parsers` → **49 passed** (10 new cases:
      5 in `test_chunking.py`, 5 in `test_parsers.py`).
- [x] A fixture CV whose headings are **title case** ("Experience", "Education", "Skills",
      "Projects") has every heading detected — the current heuristic returns `""` for all of them, and
      a test asserts the improvement → `tests/retrieval/fixtures/title_case_cv.txt` detects
      `['Summary', 'Experience', 'Education', 'Skills', 'Projects', 'Certifications']` (the name and
      title header are **not** sections), and `test_the_old_uppercase_only_rule_missed_every_title_case_heading`
      asserts the pre-T-062 predicate returns `False` for all four.
- [x] The section is **carried across a page break**: a heading on page 1 labels a chunk on page 2 →
      `test_a_heading_on_page_one_labels_a_chunk_on_page_two` (the heading is found once over the
      assembled text, so page 2's chunks carry `section == "Experience"`).
- [x] **MET — 2026-11-19 rework.** Both chains feed the model the **labelled** text:
      `prompt_text = redact_text(labelled_text(window.text))` in `chains/profile.py` and
      `chains/requirements.py`. The labels are applied **after** T-063's cut, to the window the model
      actually receives, so the cut point does not move and `document_truncated:<n>` keeps its
      meaning. Asserted at the **call site**, not at the function:
      `test_the_model_receives_the_labelled_document` (the human message carries
      `[[section: SUMMARY|SKILLS|EXPERIENCE]]` and `strip_section_labels(message) == DOCUMENT`),
      `test_a_label_is_never_evidence_but_the_heading_is` (a quote of `[[section: SKILLS]]` is
      excluded and named; a quote of `SKILLS` resolves to the heading's own span),
      `test_a_truncated_document_is_labelled_without_moving_the_cut`
      (`strip_section_labels(message) == text[:limit]`, same `document_truncated:<n>`) and
      `test_the_model_receives_the_labelled_jd` on the JD side.
- [x] The section label is **never** part of the text the quote locator searches → the labels live
      in a second artifact; `test_the_locator_never_searches_the_labels` asserts that a quote of the
      heading itself still locates (`"Experience\n\n"` → its exact span) and that
      `"[[section: Experience]]"` raises `EvidenceError`, and that `"[[section:"` never appears in
      `full_text`.
- [x] `docker compose exec ai ruff check .` → **All checks passed!**
- [x] `docker compose exec ai ruff format --check .` → **131 files already formatted**

## Files you may touch

- `apps/ai/app/retrieval/chunking.py`
- `apps/ai/app/chains/support.py`, `apps/ai/app/chains/profile.py`, `apps/ai/app/chains/requirements.py`
  (widened by the manager's review: the labels have to reach the model's prompt)
- `apps/ai/app/parsers/base.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/tests/retrieval/test_chunking.py`, `apps/ai/tests/parsers/test_parsers.py`,
  `apps/ai/tests/chains/test_profile.py`, `apps/ai/tests/chains/test_requirements.py`
- new fixtures under `apps/ai/tests/retrieval/fixtures/`

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — the score does not change
- `apps/ai/app/prompts/**` — the prompt **text** is not what this task changes; the document a chain
  hands it is. (A sentence explaining `[[section: …]]` to the model is a prompt-version change and a
  later decision — see the report.)
- `apps/web/**` — the report page does not render section labels yet

## Notes / gotchas

- **The existing heuristic is the wrong shape.** "≥80 % uppercase" finds `EXPERIENCE` and misses
  `Experience`. A heading in a resume is more reliably "a short line, alone, with blank lines around
  it" — but that rule must not delete a lone content line (a one-line section body).
- **A false positive label is cheap; a missed heading is expensive.** A wrong label misleads
  slightly; a missing heading leaves the model inferring, which is what this task exists to stop.
- **The label must not be part of the searchable text.** `resolve_evidence` searches `full_text`;
  if the labels are interleaved into that string, the offsets shift and the quotes land in the wrong
  place. **Two artifacts: the verbatim `full_text` for the locator, and the labelled text for the
  model.**
- T-061's boilerplate removal runs first, so a repeating header cannot be mistaken for a heading.
- The section vocabulary is open-ended — do not hard-code a list of CV headings.

## Research notes

- `apps/ai/app/retrieval/chunking.py` already has the shape of the answer (`section` in the
  metadata); the task is to make the heuristic real and to carry the section across pages.
- `docs/research/06-the-splitter-and-rag-recall.md` — why the repo's chunker is kept rather than
  replaced by LangChain's splitter (global offsets, page metadata, exact reconstruction). **Do not
  re-derive it.**

## Work log

- 2026-11-18 s-20261118-1315: claimed. Put a structural heading detector in `parsers/base.py` (shape,
  not vocabulary: all caps **or** title case, short, alone, not a continuation, not a date/list/URL),
  attached the per-page section to the parser's metadata, made the chunker find headings once over the
  assembled text so they carry across pages, and added the labelled-text artifact + the locator-safety
  tests. Left the one-line prompt wiring out: those two files are in the Do-not-touch list.

## Report

### 2026-11-18 · worker s-20261118-1315

**The improvement, measured.** The pre-T-062 rule ("≥80 % uppercase") returns `""` for *every* heading
of a title-case resume; the new detector finds `Summary, Experience, Education, Skills, Projects,
Certifications` on the fixture, and does **not** mistake the name/title header or a job title for a
section. The section is now a property of the **document**: a heading on page 1 labels the chunks on
page 2 (the old `_section_for` searched only within the page).

- **changed**
  - `apps/ai/app/parsers/base.py` — `Section(label, start)`, `looks_like_heading()`,
    `detect_sections()`, `section_at()`. The heading rule is **structural**, never a vocabulary list:
    short (≤ 60 chars, ≤ 6 words), heading **case** (all caps **or** title case — the second is what
    was missing), no trailing sentence punctuation, not a list item, not a URL/e-mail, not a comma
    list (unless all-caps), not a bare year. Two sequence rules make it safe on a PDF text layer: a
    heading does not *continue* the line above it (a wrapped word is not a heading), and two
    heading-like lines in a row are a heading and its first content line (`EXPERIENCE` then a job
    title) — the T-047 trap. The first line of a resume is only a heading when it is all-caps or a
    single word, because it is usually the candidate's name.
    `page_documents` now puts `metadata["section"]` on every page: the heading that precedes the
    page's first character (so the parsed-text artefact says which part each page is in).
  - `apps/ai/app/retrieval/chunking.py` — the old `_looks_like_heading`/`_section_for` pair is gone.
    `chunk_documents` finds the headings **once over the assembled text** and gives each chunk the
    last heading at or before its first character, so the section carries across pages. Offsets,
    `char_start`/`char_end`, the size limits and the exact-reconstruction contract are untouched.
  - `apps/ai/app/chains/support.py` — the **second artifact**: `labelled_text(pages)` renders the
    document with `[[section: <label>]]` at the start of each heading's line, and
    `strip_section_labels(text)` removes exactly those lines. `pages`/`full_text` stay byte-for-byte
    the document (nothing in the locator path changed), and a document with no heading is returned
    unchanged.
  - `apps/ai/tests/retrieval/fixtures/title_case_cv.txt` — a synthetic title-case CV (no personal
    data) with `Summary`, `Experience`, `Education`, `Skills`, `Projects`, `Certifications`.
  - `apps/ai/tests/retrieval/test_chunking.py` — 5 new cases: the fixture's headings detected and the
    old rule proved to miss them; the cross-page carry; the labelled text (labels present, body
    verbatim) fed through the real `profile_messages()`; the locator (heading locates, label syntax
    does not, `"[[section:"` absent from `full_text`).
  - `apps/ai/tests/parsers/test_parsers.py` — 5 new cases: the PDF's pages carry `EXPERIENCE` /
    `SKILLS`; the heading-shape rules (heading vs sentence, bullet, comma list, date, e-mail, long
    line); a wrapped line is not a heading; two heading-like lines are one heading plus content; the
    resume's first line is not a section.
- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/retrieval tests/parsers` → **49 passed**.
  - The fixture through the real code: `sections: ['Summary', 'Experience', 'Education', 'Skills',
    'Projects', 'Certifications']`; the labels are exactly those six; `strip_section_labels(labelled)
    == full_text` → **True**; the model text starts `Alex Example / Backend Engineer / (blank) /
    [[section: Summary]] / Summary` — the header is labelled only by what follows it.
  - `docker compose exec -T ai pytest -q` → **342 passed, 9 skipped** (332 + 10 new); golden gate
    `PASS`, all six metrics **1.000** (it replays fixtures, so the parser/chunker change does not move
    it); `docker compose exec -T api pytest -q` → **86 passed**; `ruff check .` → **All checks
    passed!**; `ruff format --check .` → **131 files already formatted**; `./scripts/check-drift.ps1`
    → three **MATCH** (ai == worker), *"no drift"*, exit 0.
- **issues**
  - **The live prompt does not carry the labels yet** — the one unmet Done-when item, and the reason
    is structural, not an oversight: `chains/profile.py` and `chains/requirements.py` are both in this
    task's **Do not touch** list and are T-063's files, and the chains are where the prompt string is
    built (`prompt_text = redact_text(model_text)`). The labelled artifact is complete and tested
    through the real `profile_messages()`; wiring it is
    `prompt_text = redact_text(labelled_text(pages))` in each chain. **The manager should either
    accept this as T-063's line or widen this task.**
  - **The labels cannot live in `full_text`.** The chains pass one string to both the prompt and
    `resolve_evidence`; inserting labels there would shift every offset and make a quoted heading
    unresolvable, which the new locator test pins. Two artifacts was the only correct shape.
  - **A false positive is possible and deliberately accepted**: a title-case line that is short and
    alone (`Tools I Use`) becomes a section label. The task's own rule says a wrong label is cheap and
    a missed heading is expensive; the sequence rules remove the two common cases (a wrapped line, a
    job title under a heading).
  - **A heading with a comma in mixed case is rejected** (`Skills, Tools and Languages`) unless it is
    all caps — the comma rule exists to keep a skills list line from becoming a section.
  - **Only the PDF path sets per-page `section` metadata**; `docx.py`/`plain.py` are not in this
    task's file list, so their Documents keep the old five keys. The chunker and the labelled text
    compute sections from the text for every format, so nothing depends on the metadata.
- **next**: T-063 (the span budget) — it touches both chains and `support.py`, so it is the natural
  home for the one-line prompt wiring this task could not reach. T-064's scan can already read
  `detect_sections()`.

## Manager review

### 2026-11-18 · manager s-20261118-1600 — T-062 verification — **rework**

- verdict: **rework** — the detection is excellent and every test passes, but the brief's **Goal**
  ("the code **and the model** both know which part of the document they are looking at") is **not
  met**: the labels are computed, stored and never sent. The fault is the **manager's brief**, which
  forbade the only change that would have achieved it.
- checked: the diff, the detector exercised on adversarial input, the tests, the suites, the golden
  gate and the drift check — and the two call sites, read.

**What passes (re-run by the manager):**

| box | result |
|---|---|
| the tests | `tests/retrieval tests/parsers` → **49 passed** (10 new) ✓ |
| a **title-case** CV's headings are found | the fixture detects `['Summary', 'Experience', 'Education', 'Skills', 'Projects', 'Certifications']`, and a test asserts the **old** ≥80 %-uppercase predicate returned `False` for all four title-case headings — the regression that made a flat blob of the document ✓ |
| the section is **carried across a page break** | the headings are found once over the assembled text, so a heading on page 1 labels a chunk on page 2 ✓ |
| the label is **never** in the text the locator searches | `full_text` stays byte-for-byte the document and the labels live in a **second artifact**; a quote of the heading still locates, `"[[section: Experience]]"` raises `EvidenceError`, and `"[[section:"` never appears in `full_text` ✓ — the design is right |
| the suites | ai **348 passed, 3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics **1.000**) |

**The manager's own spot-check** (a resume with a name, a title, an e-mail, a summary, an
experience block, an all-caps SKILLS line, an education block, a date, a year range, a comma list
and a long sentence):

```
sections: ['Summary', 'Experience', 'SKILLS', 'Education', 'Notes']
```

and — just as important — **not** found: the name, the title, the e-mail, "2021 - present",
"Python, FastAPI, PostgreSQL, Docker", "BSc Computer Science, University of the North",
"2014 - 2018", or the long sentence. The detector finds the headings and invents none.

**The box that fails: the labels never reach the model.**

```
apps/ai/app/chains/profile.py:108        prompt_text = redact_text(model_text)
apps/ai/app/chains/requirements.py:91     prompt_text = redact_text(model_text)
```

`labelled_text` is defined in `chains/support.py` and **used nowhere else** — the manager checked
every call site. The model's copy of the document still carries **no** section label, so the model
still *infers* that "Senior Backend Engineer" is a skill — which is the T-047 trap this task exists
to close. The feature currently changes nothing for the model.

**The manager's error, plainly.** The brief's Goal says *"the code and the model both know"*, and
its **Do not touch** list put `chains/profile.py` and `chains/requirements.py` off limits ("the
prompts change in a later task"). Those two lists cannot both hold. The worker did exactly what it
was allowed to do, **left the box open and said so** in the report — the right behaviour for a
worker — and the contradiction is mine. The scope is therefore widened to those two files.

**The fix list:**

1. **Both chains must feed the model the labelled text.** The change is small but the **truncation
   interaction** is the real work: the chains cut the document at `profile_max_chars` (12 000) and
   warn `document_truncated:<n>`. Labelling **before** the cut would move the cut point and change
   what `<n>` means; labelling **after** it means the sections must be detected **in the text the
   model will actually receive**, not in the whole document (the current `labelled_text(pages)`
   detects them in the full text). Either way the rule is: *the model sees the same document it saw
   before — the same cut point, the same `<n>` — plus the label lines.*
2. **A test at the call site**, not at the function: run the chain with a stub model (the pattern
   T-047/T-050 established) and assert that **the message the model receives** carries
   `[[section: …]]` and that `strip_section_labels(message)` is the truncated verbatim text. The
   existing test proves the *function*; the wiring is what is missing.
3. **The locator's guarantee must hold at the call site too**: a quote of `"[[section: …]]"` must
   never resolve, and a quote of the heading must still resolve to the verbatim text — the two
   artifacts stay apart.
4. The **documented** behaviour in the brief's Context must change with it: `pages_from_documents`
   is what builds the text the model reads, and after this task it builds the *labelled* copy, with
   `full_text` still the document.

**Everything else is accepted and must not be undone** — the structural detector, the cross-page
carry, the per-page section metadata, the two-artifact design, and the shape rules.

## Work log (continued)

- 2026-11-19 s-20261119-1008: rework from the manager's review. The labels are now in the message the
  chains send, applied to **T-063's window** (not the whole document) so the cut point and
  `document_truncated:<n>` cannot move; `labelled_text` takes the text it labels instead of the pages.
  Four call-site tests, plus one live extraction to prove the model does not quote the label lines.

## Report (continued)

### 2026-11-19 · worker s-20261119-1008 — the rework (the labels reach the model)

**The order of the two tasks solved the truncation problem.** T-063 landed between the review and
this rework, and it is the better half of the answer: `read_window` already chooses the cut **between
sections**, so `labelled_text` is applied to the string the model actually receives and nothing moves.
The cut point, `document_truncated:<n>` and the T-063 tests are untouched.

Fix item by item:

1. **The chains feed the model the labelled text** — `prompt_text = redact_text(labelled_text(window.text))`
   in `chains/profile.py` and `chains/requirements.py`. `labelled_text(text)` lost its `pages`
   parameter: it now labels whatever text it is given, which is the window. The sections are therefore
   detected **in the text the model receives**, exactly as the review requires; a heading in the part
   that was not read is never claimed as a section.
2. **The call-site test** — `test_the_model_receives_the_labelled_document`: the stub model's human
   message carries `[[section: SUMMARY]]`, `[[section: SKILLS]]`, `[[section: EXPERIENCE]]`, and
   `strip_section_labels(message) == DOCUMENT` (the body is the document's own bytes). Plus
   `test_a_truncated_document_is_labelled_without_moving_the_cut`:
   `strip_section_labels(message) == text[:limit]` — the same cut T-063 chose — and
   `profile.warnings[0] == "document_truncated:<n>"` with the same `n`.
3. **The locator's guarantee at the call site** — `test_a_label_is_never_evidence_but_the_heading_is`:
   a skill quoting `"[[section: SKILLS]]"` is **excluded and named** in `warnings` (the analysis
   returns), while a skill quoting `"SKILLS"` resolves to the heading's own span
   (`DOCUMENT[start:end] == "SKILLS"`). The two artifacts stay apart.
4. **The brief's Context** — updated: `pages_from_documents` builds the text; since T-063 the model
   reads `read_window(full_text, limit)`; the labels are applied to that. `files:` and **Do not touch**
   were updated too, so the brief no longer contradicts itself (the chains are in scope; `app/prompts/**`
   is the new "not here" line, with the reason).
5. **The detection function's test moved with the signature** —
   `test_the_model_text_carries_the_labels_and_the_body_stays_verbatim` now passes `full_text`, and a
   new `test_labelling_a_window_never_labels_the_part_that_was_not_read` pins the composition: after a
   cut at `Education`, `[[section: Summary]]` and `[[section: Experience]]` are present,
   `Education` is absent, and `strip_section_labels(labelled) == window.text`.

**One T-063 test had to change, and the review is why.** `test_a_document_under_the_budget_is_unchanged`
asserted the prompt was byte-identical to the pre-T-062 prompt. The review's own rule is *"the same
document it saw before — the same cut point, the same `<n>` — plus the label lines"*, so it now asserts
`strip_section_labels(message) == profile_messages(redact_text(DOCUMENT))[1].content` plus
`"[[section:" in message`: the body is byte-identical, the labels are the only addition.

- **changed**
  - `apps/ai/app/chains/support.py` — `labelled_text(text)`: labels the given text (was: the pages),
    with the docstring saying to call it with the `read_window` prefix.
  - `apps/ai/app/chains/profile.py`, `requirements.py` — `redact_text(labelled_text(window.text))`;
    module docstrings name the step.
  - `apps/ai/tests/retrieval/test_chunking.py` — the signature update plus the window test.
  - `apps/ai/tests/chains/test_profile.py` — 3 call-site tests; the T-063 "unchanged" test now asserts
    the body-verbatim contract.
  - `apps/ai/tests/chains/test_requirements.py` — the JD call-site test.
  - `docs/tasks/T-062-section-detection-and-labels.md` — Context, files, Do-not-touch, this report.
- **verified** (real output)
  - `docker compose exec ai pytest -q tests/retrieval tests/chains` → **86 passed, 3 skipped**.
  - `docker compose exec ai pytest -q` (keys unset) → **355 passed, 9 skipped** (350 before + 5 new);
    `tests/golden` → **verdict: PASS**, all six metrics **1.000**.
  - `docker compose exec api pytest -q` → **86 passed**.
  - `ruff check .` → **All checks passed!**; `ruff format --check .` → **131 files already formatted**.
  - `./scripts/check-drift.ps1` → **three MATCH** (ai == worker), *"no drift"*, exit 0.
  - **Live, one real extraction** of a synthetic title-case resume (4 sections: Summary, Experience,
    Education, Skills): `skills: 7 | roles: 1 | education: 1`, `role titles: ['Senior Backend Engineer']`,
    `years: 8.0`, **`warnings: []`**. Every skill was found, the title landed in `roles` and not in
    `skills` (the T-047 trap), and **no item was dropped**, so the model never quoted a label line.
- **issues**
  - **The model is not told what `[[section: …]]` means.** The label is self-describing and the live run
    needed no explanation (no exclusion), but a model that quotes a label line gets that item excluded
    (visible, never silent). One sentence in `PROFILE_SYSTEM_PROMPT` / `REQUIREMENTS_SYSTEM_PROMPT` plus
    a version bump (`p2` → `p3`) is the tidy follow-up; `app/prompts/**` was not in this task's files and
    the prompt version is a golden-dataset decision, so it is left to the manager.
  - **A mixed-case JD heading is not labelled**: `"Nice to have:"` fails the title-case rule (`have` is a
    lowercase content word), so only `"Required:"` arrives as a section. Pinned by an assertion in the
    JD test so nobody "fixes" it by accident; a case-insensitive heading rule is a detector change with
    its own false positives ("the candidate must have …").
  - **`document_unread:` and the labels can disagree in wording**: the warning names sections by the
    detector's labels, which are the document's own headings — the same vocabulary the model sees.
  - No behavioural claim is made about **accuracy** from the single live run: it is one document, one
    sample, and it is recorded as a shape ("7 skills, 0 warnings"), not as a metric.
- **next**: T-064 (the deterministic scan), which reads `detect_sections()` and the labels; T-072 (the
  page must say what was not read) is the other open thread.

## Manager review (the rework)

### 2026-11-19 · manager s-20261119-1200 — T-062 verification (the rework) — **accepted**

- verdict: **accepted** — the labels reach the model, the cut point does not move, and the two
  artifacts stay apart. The manager's live call captures the real message the provider receives.
- checked: the diff, the two call sites, the call-site tests, the suites, the golden gate, the
  drift check, and a **live extraction** with the real model.

**The wiring, as the manager reads it.** Both chains now call
`redact_text(labelled_text(window.text))` — the labels are applied to **T-063's window**, not to the
whole document, so the cut point and `document_truncated:<n>` **cannot move** and the sections are
detected in exactly the string the model receives (a heading in the unread tail is never claimed).
`labelled_text` takes the text it labels (it used to take the pages) — which is what makes that
possible.

**The live proof** (the manager's own script, the real provider, a title-case resume whose job
title is exactly the T-047 trap):

```
the message the model received:
  … [[section: SUMMARY]] / [[section: EXPERIENCE]] / [[section: EDUCATION]] / [[section: SKILLS]] …
the labels are in it: True
the body's own words are still there: True

what the chain made of it:
  skills    : ['Python', 'FastAPI', 'PostgreSQL', 'Docker', 'Kubernetes', 'AWS', 'Terraform', 'Git']
  roles     : ['Senior Backend Engineer', 'Backend Engineer']
  education : ['University of the North']
  years     : 6.0
  warnings  : []
  a job title leaked into skills: False
```

That last line is the whole point of this task: **"Senior Backend Engineer" landed in `roles`**,
not in `skills`. Without the labels the same document made the model quote a job title as a skill —
the failure the manager reproduced twice on the user's real PDF (T-047).

**The two artifacts stay apart, proven at the call site:**
- a model that quotes `"[[section: SKILLS]]"` has that item **dropped and named** (it cannot cite
  the tool's own line) — and the heading itself, `"SKILLS"`, resolves to the heading's own span in
  the document ✓;
- a truncated document is labelled **without moving the cut**: `strip_section_labels(message) ==
  text[:limit]`, with the same `document_truncated:<n>` ✓.

**The suites.** `tests/chains tests/retrieval tests/analysis` → **125 passed** · ai **361 passed,
3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics **1.000**) · the
drift check **3x MATCH**.

**Accepted.** T-062 is done: the document's sections are found by shape, carried across pages, and
now **shown to the model** — so the model no longer has to infer that a job title is a skill. The
brief's Context, files and Do-not-touch lists were corrected with the change (the manager's item 4).


