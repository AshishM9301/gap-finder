# T-063 · The span budget: no more silent truncation

- status: done
- quest: Q6
- depends: none
- owner: -
- updated: 2026-11-19 09:00
- files: apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/app/core/config.py, apps/ai/app/analysis/report.py, apps/ai/tests/chains/test_profile.py, apps/ai/tests/chains/test_requirements.py, apps/ai/tests/analysis/test_report.py

## Goal

`profile_max_chars = 12000` and `requirements_max_chars = 12000` cut the input with `truncate_to`,
which stops at the last paragraph break before the limit. **The tail of a long CV is never extracted
at all** — the skills in it are invisible, so the matcher reports them as gaps, and the report tells
the user to learn skills they already have. The only hint is a `document_truncated:<n>` warning.

"Good" means: a document is read **whole** (or in labelled spans that are never cut mid-sentence),
the budget is expressed in a unit that cannot cut a claim in half, and the report says plainly how
much was not read.

## Context you need

- `apps/ai/app/chains/support.py` — `truncate_to` and `pages_from_documents`.
- `apps/ai/app/core/config.py` — `profile_max_chars`, `requirements_max_chars`, `chunk_max_chars`.
- `apps/ai/app/chains/profile.py`, `requirements.py` — where the truncation happens and where the
  `document_truncated` warning is raised.
- `apps/ai/app/analysis/report.py` — `REPORT_KEYS` and the `warnings` channel.

## Done when

- [x] `docker compose exec ai pytest -q tests/chains tests/analysis` → **97 passed, 3 skipped**
      (the skips are the live-provider tests; 8 new cases).
- [x] A **30 000-character** fixture CV is read **whole**: every skill in the last 1 000 characters is
      present in the extracted profile. Today it is not — a test asserts the new behaviour and would
      fail on the old code → `_long_cv()` builds a **30 040**-character CV whose tail line starts at
      **29 948** ("Kubernetes" at 29 956); `test_a_thirty_thousand_character_cv_is_read_whole` asserts
      the tail line **is in the message the model received**, the tail skills are in the profile, and
      no `document_truncated` warning is raised — and pins the regression with
      `assert TAIL_SKILLS not in text[:12_000]`. The same document at the old budget:
      `read_window(text, 12000)` → 11 937 chars kept, "cut inside `EXPERIENCE`", `SKILLS` reported as
      left out, tail absent.
- [x] The budget can no longer cut **mid-claim**: the cut happens between labelled spans (or between
      sections), never inside a sentence that carries a skill →
      `test_the_cut_lands_between_sections_never_inside_a_claim` (limit at the `EDUCATION` heading →
      `window.text == text[:limit]`, `cut_section is None`, `dropped_sections == ("EDUCATION",
      "CERTIFICATIONS")`) and `test_a_section_bigger_than_the_whole_budget_is_cut_between_lines` (a
      section bigger than the budget is cut at a **line** break: the document's next character is
      `"\n"` and `window.text.splitlines()` is a prefix of the document's lines).
- [x] When something still cannot be read, the report says **how much** and **what kind of thing** was
      dropped — the warning keeps the `document_truncated` shape so the page's existing copy still
      renders, and it names the drop count → `document_truncated:<chars>` unchanged, plus one
      `document_unread:` line per kind: `the end of the section 'EXPERIENCE' in your resume was not
      read` and `1 whole section of your resume was not read (CERTIFICATIONS)`
      (`test_the_warning_says_how_much_and_what_kind`, `test_a_cut_inside_a_section_names_that_section`,
      `test_the_chain_reports_the_dropped_sections_it_was_told_about`,
      `test_the_truncation_warning_reaches_the_payload_with_its_kind` in the report tests).
- [x] A document under the budget is **unchanged**: the extracted profile is byte-identical to the
      old behaviour for the existing fixtures → `test_a_document_under_the_budget_is_unchanged` asserts
      the model's message is **byte-identical** to `profile_messages(redact_text(DOCUMENT))` and that
      `warnings == []`; every existing chain/analysis test passes untouched.
- [x] `docker compose exec ai ruff check .` → **All checks passed!**
- [x] `docker compose exec ai ruff format --check .` → **131 files already formatted**

## Files you may touch

- `apps/ai/app/chains/support.py`, `profile.py`, `requirements.py`
- `apps/ai/app/core/config.py` (the two `*_max_chars` settings and any new one)
- `apps/ai/app/analysis/report.py` (only the `warnings` copy)
- `apps/ai/tests/chains/test_profile.py`, `tests/chains/test_requirements.py`,
  `apps/ai/tests/analysis/test_report.py`
- new fixtures under `apps/ai/tests/chains/fixtures/`

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — the score and its factors do not change
- `apps/ai/app/services/pipeline.py` — the pipeline's call order is unchanged
- `apps/web/**` — the page renders the warning already; no copy change is in scope

## Notes / gotchas

- **Do not simply raise the number and call it done.** The limit exists for a reason (prompt size,
  and the model's attention over a very long flat blob). Raising it without changing the *unit* of
  the cut re-creates the same bug at a higher number: a cut inside a bullet that carries a skill.
- `truncate_to` prefers a paragraph break, then `". "`, then `" "`. It **never** cuts inside a word
  today — keep that property.
- The warning's **shape** matters: `docs/API.md` §4 and the report page's coverage note render
  `warnings` as free text, and the golden dataset's labels may reference a `document_truncated` entry.
  Change the wording, not the key.
- The JD side (`requirements_max_chars`) matters less — a job description is 2–5 000 characters — but
  the same rule applies: never cut a requirement in half.

## Research notes

- The measured per-step latency (T-060) is what tells you how much prompt the budget can afford.
  Coordinate with the manager if this task's budget depends on it.
- `docs/research/06-the-splitter-and-rag-recall.md` — the token arithmetic that makes the prompt a
  small share of a call. **Do not re-derive it.**
- **What this task did with that arithmetic (2026-11-18).** T-060 measured a ~2 300-char document at
  ~3 000 tokens and **99 % model time**, of which almost all is decode — so input size is not the
  clock, the **number of calls** is. The budget was therefore raised from 12 000 to **48 000**
  characters (≈12 000 tokens, the input side of one call) and the *unit* was changed: the cut is now
  section-aligned (`read_window`). A 30 040-char CV costs ≈7 500 input tokens; no new call.

## Work log

- 2026-11-18 s-20261118-1317: claimed. Replaced the char-window `truncate_to` with `read_window`: a
  prefix cut between sections (the unit that carries a claim, T-062's labels), between lines inside a
  section bigger than the budget, and adapted the warning to name the unit (`document_unread:` lines)
  while keeping `document_truncated:<n>`. Raised both budgets to 48 000 with the T-060 arithmetic
  written down. 8 new tests; nothing else moved.

## Report

### 2026-11-18 · worker s-20261118-1317

**The bug, reproduced before the fix.** At the old budget the tail of a 30 040-char CV is invisible:

```
read_window(text, 12000)  ->  11937 chars kept, cut inside 'EXPERIENCE',
                              dropped ('SKILLS',), tail absent
warnings: ['document_truncated:16792',
           "document_unread:the end of the section 'EXPERIENCE' in your resume was not read",
           'document_unread:1 whole section of your resume was not read (SKILLS)']
read_window(text, 48000)  ->  30040 chars kept, dropped 0, warnings []
```

At the new budget the document is read whole. That tail-drop **is** the false-gap mechanism: the
matcher never sees the skills, so it reports them as gaps and the report tells the user to learn what
they already have.

- **changed**
  - `apps/ai/app/chains/support.py` — `truncate_to` is gone; it cut a **character** window and its
    best break was a paragraph or a sentence, so a bullet line could be halved. In its place:
    - `ReadWindow(text, dropped_chars, dropped_sections, cut_section)` — the prefix the model reads
      and what was left unread, with `warnings(document=…)` producing the payload's warning;
    - `_spans()` — the document as contiguous spans, one per detected section (T-062), plus the
      opening (name and contact lines);
    - `_cut_within()` — the last break of the safest kind before the limit (paragraph → **line** →
      sentence → space), never before the span being read and never past the window's midpoint, with
      a final word-boundary back-off so a word is never split;
    - `read_window()` — three cases: the document fits (read whole, byte for byte); it does not and
      has sections (whole sections in document order, the crossing section cut at a line break, later
      sections named as dropped); it does not and has no sections (paragraph/line/sentence/space
      break).
  - `apps/ai/app/chains/profile.py`, `requirements.py` — `window = read_window(full_text, limit)` and
    `warnings.extend(window.warnings(document="your resume" | "the job description"))`; the prompt is
    built from `window.text`. `pages`/`full_text` are untouched, so every quote still resolves against
    the **whole** document.
  - `apps/ai/app/core/config.py` — `profile_max_chars` and `requirements_max_chars` 12 000 → **48 000**,
    with the reason in the comment (T-060: the document is ~3 000 tokens ≈1 % of a call; the number of
    calls is the clock — so the number alone was never the fix, the unit was).
  - `apps/ai/tests/chains/test_profile.py` — 7 new cases: the 30 040-char CV read whole (and the
    pre-T-063 regression pinned), a short document byte-identical, the cut on a section boundary, a
    section bigger than the budget cut on a line break, the warning's amount + unit, a cut inside a
    section naming it, and the chain surfacing both to `warnings`.
  - `apps/ai/tests/chains/test_requirements.py` — the truncation test became
    `test_a_long_jd_is_cut_between_sections_and_says_so`: the unread block is not in the prompt, the
    amount is exact, and the dropped section is named.
  - `apps/ai/tests/analysis/test_report.py` — `test_the_truncation_warning_reaches_the_payload_with_its_kind`:
    the payload carries both lines, the amount is still a machine-readable number, and it is not
    mistaken for a dropped claim.
  - `docs/API.md` §4 — the `warnings` bullet gained the `document_unread:` sentence (the shape
    `docs/API.md` documents would otherwise be stale). One paragraph; no contract key changed.
- **verified** (real output)
  - `docker compose exec ai pytest -q tests/chains tests/analysis` (keys unset) → **97 passed,
    3 skipped**; with the live keys present the same two suites → **100 passed** (the 3 live
    provider tests ran and passed).
  - `docker compose exec ai pytest -q` (keys unset) → **350 passed, 9 skipped** (342 before + 8 new);
    `tests/golden` → **verdict: PASS**, `match_recall` / `match_precision` / `citation_correctness` /
    `label_agreement` / `checks_agreement` / `score_stability` = **1.000** (it replays fixtures, so a
    budget change does not move the metrics).
  - `docker compose exec api pytest -q` → **86 passed**.
  - `ruff check .` → **All checks passed!**; `ruff format --check .` → **131 files already formatted**.
  - `./scripts/check-drift.ps1` → **three MATCH** (ai == worker), *"no drift"*, exit 0, after
    rebuilding and recreating `ai` and `worker`.
- **issues**
  - **T-062's rework and this task meet at the same two lines.** T-062's fix list says the model must
    see *"the same cut point, the same `<n>`"* — true when it was written, but T-063 is precisely the
    change of the cut point. The composition is clean and should be done in T-062's rework: label the
    text **after** the window (`labelled_text(pages)` currently detects sections in the whole
    document), i.e. detect sections inside `window.text`; `document_truncated:<n>` keeps its meaning
    (characters not read) either way. Nothing in this task labels anything.
  - **The page still does not render a truncation warning.** The payload carries
    `document_truncated:` / `document_unread:`, but the report page's only warning surface is
    `coverageNotes`, which reads `Excluded '…'` lines. `apps/web/**` is in this task's **Do not touch**
    list, so the user sees this only once a later task renders it — worth one line in T-070.
  - **A prefix cut can still drop a trailing `SKILLS` section** when a document is over budget (the
    demo above shows exactly that). It is now *named* rather than silent, which is the task's bar, but
    a "keep every section, shrink the biggest" allocation would be better if long documents turn out
    to be common. Deliberately not done: a hole in the document cannot be described to the user.
  - **The 48 000 default is arithmetic, not a measurement.** It is ≈12 000 input tokens on a call
    whose clock is decode; confirming it with a real 30k-char analysis (≈5 min, real tokens) was not
    run — the Done-when boxes are all offline and the live chain tests use the short fixtures.
  - **`document_truncated:<n>` still does not say which document** when both sides are cut; the
    `document_unread:` lines do (`your resume` / `the job description`).
- **next**: **T-062's rework** (widened: feed the model the labelled text, with the labels detected in
  the window T-063 now returns, and assert it at the call site), then **T-064** (the deterministic
  scan), which is the first consumer of both.

## Manager review

### 2026-11-19 · manager s-20261119-0900 — T-063 verification — **accepted**

- verdict: **accepted** — every `## Done when` check passes, re-run by the manager, and the "unit"
  is now a **section** (T-062's), not a character count. One gap goes to a new task: the **page**
  still does not show what went unread.
- checked: the diff, the window exercised on adversarial input, the tests, the suites, the golden
  gate, the drift check, and where the warnings actually land.

**What passes (re-run by the manager, the real numbers):**

| box | result |
|---|---|
| the tests | `tests/chains tests/analysis` → **100 passed** (8 new) ✓ |
| a **30 000-character** CV is read **whole** | the fixture is 30 040 chars with its tail skill at 29 956; the test asserts the tail line **is in the message the model received** and pins the regression (`TAIL_SKILLS not in text[:12_000]`) ✓ — the budget moved 12 000 → **48 000**, and the reason is T-060's: the document is ~1 % of a call, so the *number* was never the fix — the *unit* was |
| the budget cannot cut **mid-claim** | the cut lands **between sections**, or between **lines** when one section is bigger than the whole budget ✓ |
| the report says **how much** and **what kind** | `document_truncated:<chars>` keeps its shape (so `docs/API.md` §4 stays true) and each drop adds a `document_unread:` line naming the unit — *"the end of the section 'EXPERIENCE' in your resume was not read"*, *"1 whole section of your resume was not read (CERTIFICATIONS)"* ✓ |
| a document under the budget is **unchanged** | the model's message is **byte-identical** to `profile_messages(redact_text(DOCUMENT))` and `warnings == []` ✓ |
| the suites | ai **356 passed, 3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics **1.000**) · the drift check **3x MATCH** ✓ |

**The manager's own exercise of the window** (a resume with six sections, a budget of 3000 and 600):

```
limit  3000 -> read 2947, dropped 913 | cut inside 'Certifications' | dropped whole: ('Projects',)
                document_truncated:913
                document_unread:the end of the section 'Certifications' in your resume was not read
                document_unread:1 whole section of your resume was not read (Projects)
limit   600 -> read  596, dropped 3264 | cut inside 'Summary' | dropped whole: Experience, Skills, Education, …
```

and the two properties that matter, asserted at every limit:

```
fits -> byte-identical: True | dropped: 0 | warnings: []
the next character after every cut is "\n"  (a line boundary: True)
the last line of every window is complete ("...Kubernetes, Helm")  -> no claim is halved
```

**The design, as the manager reads it.** The window is always a **prefix** — a cut in the middle
would hand the model a document with a hole, and a hole cannot be described to the user. The cut is
sought past the window's midpoint first (a window that reads almost nothing is worse than a slightly
long one), then after the span being read, and the markers are ordered by safety: a **paragraph**, a
**line**, a **sentence**, a **space** — a line before a sentence, because a line is the unit that
carries a claim. `pages`/`full_text` are untouched, so **every quote still resolves against the
whole document** while the model reads a prefix of it.

**The gap that goes to a new task: the *page* never shows it.** The chain, the payload and the
**Markdown download** all carry the `document_unread:` lines ✓ — but the web's `coverage.ts` reads
`report.warnings` and keeps only the `Excluded '…' from …` ones, so **the truncation warnings are
dropped on the page** (the web's own test documents it: the fixture carries
`"document_truncated:120"` and the count stays *2*). So the truncation is loud in the API and
silent in the browser — the one place most people read. It is **not** a regression (the page never
rendered `document_truncated` either) and it is rare now that the budget is 48 000 — but "no more
**silent** truncation" is only true once the page says it. That is **T-072**, and the manager has
written it.

**Accepted.** T-063 is done: a long CV is read whole, a cut cannot halve a claim, and what was not
read is named in the unit it was dropped in.


