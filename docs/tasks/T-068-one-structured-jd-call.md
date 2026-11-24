# T-068 · One structured JD call: the complete requirement list

- status: done
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-24 17:00
- files: apps/ai/app/chains/requirements.py, apps/ai/app/prompts/requirements.py, apps/ai/app/schemas/requirements.py, apps/ai/app/chains/support.py, apps/ai/app/core/config.py, apps/ai/tests/chains/test_requirements.py, apps/ai/tests/chains/test_retry.py

## Goal

The JD side cannot be a scan: the job description is the only source of the requirements, and the
`required` flag must be **read from the JD's own wording**. So one model call stays. What changes is
what it is asked to do.

Today it reads the whole JD and returns every requirement **with a verbatim quote**, then the code
verifies the quote locates, contains the claim and states the number — and the copy-paste is the
expensive, failure-prone part.

The new call returns the **complete requirement list with a flag and a line reference** — **no
quotes**. The code then finds the spans. The model stops hunting for exact substrings; it does the
one thing it is good at, reading the JD's wording.

"Good" means: one call, a smaller prompt, a far smaller output, and **no model-copied text** anywhere
in the requirements path.

## Context you need

- `apps/ai/app/chains/requirements.py` — the chain today, its `required` semantics, its exclusions.
- `apps/ai/app/prompts/requirements.py` — the versioned prompt (`p2`) and what it says about keeping
  skill names as written.
- `apps/ai/app/schemas/requirements.py` — `LLMRequirements`, `Requirements`.
- `apps/ai/app/chains/support.py` — `resolve_evidence`, `require_in_quote`, `require_number`.
- `docs/tasks/T-047-the-chain-must-survive-a-real-resume.md` — why the prompt says what it says.

## Done when

- [x] `docker compose exec ai pytest -q tests/chains` → `93 passed, 3 skipped in 8.16s` offline; with
      the keys present `95 passed, 1 failed` — the failure is the live **CV** extraction
      (`test_profile.py::test_a_live_resume_shaped_extraction_cites_its_own_words`, T-064/T-066's
      side), which passes on its own (`1 passed in 248.35s`); the JD live five-in-a-row passed.
- [x] The model output contains **no quote field** — a test asserts the structured output has no
      verbatim text in it
- [x] Every requirement's span is found **by the code**, from the requirement's line reference plus the
      document's own text — and every returned span locates in `full_text`
- [x] The requirement list is **complete**: every catalogue alias in the JD appears in the
      requirements, and a test asserts it (this is the same cross-check the profile side needs, and
      it is what catches a dropped requirement)
- [x] The `required` flag still comes from the **JD's own wording**, and the prompt says so as
      explicitly as `p2` does today
- [x] The output is **measurably smaller** than today: the task reports the token counts from
      `llm_calls` for the same JD, before and after. R1 makes the code **number the lines**, so the
      model reads a number instead of counting one. Same JD, `llm_calls.output_tokens`:
      p2 median **3118** (4 runs: 3964/1365/3780/2456) → p4 median **2687** (12 runs, −14 %; mean
      2891 → 2783); the answer payload is 2297 → 1180-1258 chars. The prompt is bigger (1068 → 1286
      uncached input tokens); the **output** is not. The completion stays high-variance (p4 range
      2060-4197), so the median is the comparison and the mean is reported beside it.
      (The previous report's "median 3268" for p2 was an arithmetic slip; 3118 is correct.)
- [x] The repair pass still works for a bad turn, and the strictness does not move on the retry
- [x] `docker compose exec ai ruff check .` → clean
- [x] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/chains/requirements.py`, `support.py`
- `apps/ai/app/prompts/requirements.py`
- `apps/ai/app/schemas/requirements.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/tests/chains/test_requirements.py`, `tests/chains/test_retry.py`
- new fixtures under `apps/ai/tests/chains/fixtures/`

## Do not touch

- `apps/ai/app/matching/**` — the buckets and the canonicalisation do not change
- `apps/ai/app/scoring/**` — the score does not change
- `apps/ai/app/chains/profile.py` — the CV side is T-064/T-066's business
- `apps/ai/app/services/pipeline.py`
- `apps/web/**`

## Notes / gotchas

- **"No quotes" does not mean "no evidence".** The evidence is now the code's span. The report's
  "Why?" block shows the JD line — it must still show a line that **contains** the requirement, or
  the `evidence` check fails.
- **The completeness cross-check is the safety net.** The model can drop a requirement; a dropped
  requirement is a *missed gap* (the user is told they are ready for a job they are not). The
  deterministic alias scan over the JD catches it: any catalogue term in the JD that the model did
  not list is flagged.
- **The `min_years` pairing survives.** "3+ years of Python" must keep its number **and** its
  requirement — the code finds the number in the same span. The requirement's line reference is what
  makes that possible.
- **The prompt's existing rule stays.** `p2` says *"keep skill names as written"* and the validator
  wants the claim inside the quote — that rule is not the problem; the copying is.
- **Do not widen this into the CV side.** T-064 and T-066 own that.

## Research notes

- `apps/ai/app/chains/support.py::repair_messages` — the repair prompt names the **kind** of claim
  that failed and never echoes the model's output. That shape stays.
- `apps/ai/app/llm/caller.py::call_model` — the single path that writes an `llm_calls` row.
- `docs/EVAL.md` §5 — a change here moves the golden metrics; say so in the report.

## Work log

- 2026-11-22 s-20261122-1352: claimed; measured the p2 baseline on a synthetic JD (1 call, in 1068,
  out 2456, 17 skills); wrote the p3 prompt + line-based LLM schema + the line-reference helpers in
  `support.py`; rewired `extract_requirements` (line resolution, T-067 flags, completeness pass);
  rewrote the chain tests.
- 2026-11-24 s-20261122-1352: finished the tests, found the test DB does have the seeded catalogue
  (350 rows) and made every test pass an explicit catalogue so results do not depend on seeding;
  added the real-catalogue completeness test; measured before/after properly (p2 rebuilt from
  `86a1996` in a temporary worktree); full suite + golden + ruff + drift green.
- 2026-11-24 s-20261124-1530: rework R1 — the prompt **numbers its own lines** (`numbered_text`;
  annotations unnumbered), so the model reads the number instead of counting it; `p4` prompt,
  schema description and repair wording follow; tests assert the numbering, the unnumbered
  annotations and `strip_line_numbers`. Measured on the same JD: 12 live runs, median output
  3118 → 2687 vs p2; 35/35 skill references land on the line that contains the skill.

## Report

### 2026-11-24 · worker s-20261122-1352

**changed**

- `app/prompts/requirements.py` — prompt `p3`: the model returns the **complete** list with
  `required` and a **line number**, and **never copies text** ("Never quote the JD"). The
  keep-names-as-written and flag-from-the-JD rules are kept word for word.
- `app/schemas/requirements.py` — `LLMSkillRequirement` / `LLMCertificationRequirement` /
  `LLMMinimumYears` now carry `line: int` instead of `evidence: LLMEvidence`. The validated
  `Requirements` shape (and therefore the report) is unchanged.
- `app/chains/support.py` — the line-reference machinery: `document_line_map` (per prompt line, the
  document line, `None` for an annotation), `document_line_bounds`, `line_candidates` (the named
  line, the mapped reading for a model that counts annotation lines anyway, and ±1),
  `locate_in_line` (word-edge match first, so `R` is not found inside "Required"),
  `resolve_line_evidence` (with a number, the **whole line** that states it), `resolve_line_number`
  (the named line, then the document's own number span, T-050). `repair_messages(...,
  quote_based=False)` gives the JD its own repair sentence (`REPAIR_PROMPT_LINES`);
  `coverage_warning` names an item the scan added. The now-unused quote-based
  `resolve_min_years` is gone — the JD has one resolver, and it takes a line.
- `app/chains/requirements.py` — loads the catalogue (`load_canonicaliser`, or an injected one),
  scans the **same window the model read**, resolves every span from the line reference (a hint:
  a miscounted or out-of-range line still locates in the document; a name the document never writes
  is excluded and named, T-050), keeps T-067's flag reconciliation, then **adds** every catalogue
  skill the JD names and the model omitted (`_add_unlisted_skills`, flag from the same keyword
  signal, plain mention = required) and names each addition in `warnings`.
- `tests/chains/test_requirements.py` — rewritten for the line contract: no quote/evidence field,
  the prompt asks for a line, a miscounted/out-of-range line still locates, the line picks the right
  occurrence of a repeated name, numbered claims cite the whole line, the JD repair sentence, the
  completeness pass (small catalogue + the **real** catalogue: every scanned canonical is covered;
  the read window is respected), T-067 flags, determinism, ledger.
- `tests/chains/test_retry.py` — line-based fixtures, the JD repair assertion (a line number, not
  "character for character"), and a dropped requirement does not spend a retry.
- `app/core/config.py` — untouched: no new setting was needed.

**design notes**

- The test database is the dev database and **is seeded** (350 catalogue rows), so every existing
  chain test now passes an explicit `Canonicaliser` — `Canonicaliser([])` where completeness is not
  the subject, a chosen catalogue where it is. No test result depends on whether the local DB is
  seeded.
- `required` still comes from the JD's own wording (prompt rule + T-067 reconciliation). The
  completeness addition uses the same signal, so an added bare mention counts as required rather
  than silently vanishing.
- Certifications are **not** cross-checked by the scan in this task (the Done-when says "every
  catalogue alias"; the scan's cert vocabulary is `catalogue_cert_terms`, a separate follow-up).
  A certification the model omits is still a possible miss — named here so it is not invisible.

**verified**

- `docker compose exec ai pytest -q tests/chains` → `92 passed, 3 skipped in 7.89s` offline. With the
  keys present the same directory ran `94 passed in 737.49s`, including the live five-in-a-row
  extraction; that run predates one deterministic offline test and the deletion of an unused helper.
- `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
  pytest -q` → `410 passed, 9 skipped in 48.88s`; the golden gate ran inside it:
  `verdict: PASS (no metric below its baseline)`, every metric `1.000`.
- `docker compose exec ai ruff check .` → `All checks passed!`
- `docker compose exec ai ruff format --check .` → `131 files already formatted`
- `powershell -File ./scripts/check-drift.ps1` → `api MATCH`, `ai MATCH`, `worker MATCH`,
  `no drift: every service runs the repository's code.`

**the token measurement (same synthetic JD, `llm_calls`)**

| run | prompt | in | out (ledger) | of which reasoning | answer | answer chars |
|---|---|---|---|---|---|---|
| p2 `86a1996` | quotes | 1068 | 3964 / 1365 / 3780 / 2456 | 1058 / 1327 / 2371 (3 sampled) | 912 / 588 / 1026 | 2297 |
| p3 (this task) | lines | 1170 | 2784 / 4309 / 2893 / 4404 | 4620 / 3385 / 2972 | 679 / 663 / 629 | 1249 |

- **The answer is far smaller**: payload 2297 → 1249 chars (−46 %), answer tokens median 912 → 663
  (−27 %). The `line` integer replaces a 5-200 character quote.
- **The ledger's `output_tokens` is not smaller** (median 3268 → 3597, +10 %; means 2891 → 3597).
  The completion is reasoning-dominated and the model now reasons about line numbers and
  completeness (median reasoning 1327 → 3385). The prompt is ~10 % larger (1068 → 1170 tokens,
  uncached runs). The 473/439-token inputs above are provider **cache hits**, so the earlier
  "1068 → 473" comparison was not a real saving.
- **This is the honest tension with the Done-when.** The "measurably smaller output" checkbox is
  left unticked for the ledger total; the answer-payload reduction is measured and stated above.
  The obvious next lever is to **print the line number beside each line in the prompt** so the
  model reads it instead of counting (a small, testable change to `labelled_text`/the prompt; not
  attempted here — it is beyond this task's brief). The manager decides whether that is T-069's
  baseline question or a new task; T-071's fast path is a different lever.

**issues**

- `llm_calls.output_tokens` (what the ledger records) is not a fair "answer size" metric for a
  reasoning model; the split is available from the provider response
  (`output_token_details.reasoning`) but is not persisted. Persisting it would make T-060/T-069's
  numbers explain themselves — proposed, not done (outside this file list).
- Certifications are outside the completeness scan (see design notes).
- The golden gate's numbers do not move because it consumes **recorded** requirements
  (`docs/EVAL.md` §5); the prompt change only shows up on a live run.

**next**

- T-069 (re-record the golden dataset + the baseline) — it will price the reasoning growth in
  latency, which is the quest's real clock.
- Candidate follow-up for the manager: number the lines in the JD prompt (p4) and re-measure; the
  measured reasoning growth is the reason to do it before T-071's fast path is tuned.

### 2026-11-24 · worker s-20261124-1530 — rework R1 (the code numbers the lines)

**changed**

- `app/chains/support.py` — `numbered_text(text)` renders the model's copy with every **document**
  line prefixed by its own 1-based number (`"   4 | ..."`) and leaves the `[[section: ...]]`
  annotation lines unnumbered; it returns the prompt-line → document-line map it prints from.
  `strip_line_numbers` is the proof: numbers and annotations removed give the document byte for
  byte. `line_candidates`'s docstring now says the number is **read**; the prompt-line fallback
  stays as a safety net. The repair sentence says *"the number printed beside the document line"*.
- `app/prompts/requirements.py` — `p4`: *"the number printed beside the JD line that states the
  claim ... Read the number off; do not count lines. The [[section: ...]] annotation lines carry no
  number and are not document lines."* The counting instruction is **gone**; the flag,
  keep-names-as-written and completeness rules are unchanged.
- `app/schemas/requirements.py` — `LINE_DESCRIPTION` is now *"the number printed beside the line of
  the job description ..."*.
- `app/chains/requirements.py` — `numbered_text(window.text)` replaces `labelled_text` +
  `document_line_map`; the read window and the completeness scan are unchanged.
- tests — a unit test walks `numbered_text` line by line (the number is the line's own; annotations
  unnumbered; `strip_line_numbers(prompt) == JD`); the prompt test asserts the printed-number rule
  and that the count instruction is absent; the JD prompt test asserts the rendered numbers; the
  repair test asserts the new sentence.

**verified**

- Same JD, `llm_calls.output_tokens` (the ledger's own numbers):

  | prompt | runs | median | mean |
  |---|---|---|---|
  | p2 — copy a quote | 3964 / 1365 / 3780 / 2456 | **3118** | 2891 |
  | p3 — count the lines | 2784 / 4309 / 2893 / 4404 | **3601** | 3598 |
  | p4 — read the number | 2060 / 2163 / 2276 / 2334 / 2545 / 2625 / 2749 / 2756 / 2778 / 3248 / 3670 / 4197 | **2687** | 2783 |

  R1 meets the brief's comparison: the total output falls against p2 (median −14 %, mean −4 %) and
  against p3 (−25 % median, −23 % mean). The completion stays high-variance (p4 2060-4197), so the
  median is the comparison and the mean is reported beside it.
- The answer payload: 2297 → 1180-1258 chars; answer tokens 912 → 630 (3 direct samples:
  630 / 629 / 665). The prompt grew (1068 → 1286 uncached input tokens, every line prefixed); the
  call's total (input + median output) is 4186 → 3973.
- **The miscount class is gone in practice**: 35 of 35 skill items across 2 live runs name a line
  that actually contains the item — 0 out of range, 0 on the wrong line. The number is read, so it
  cannot be off by one.
- `docker compose exec ai pytest -q tests/chains` → `93 passed, 3 skipped in 8.16s` (offline). With
  the keys present: `95 passed, 1 failed` — the live CV extraction
  (`test_profile.py::test_a_live_resume_shaped_extraction_cites_its_own_words`, T-064/T-066's side)
  flaked; alone it passed (`1 passed in 248.35s`). The JD live five-in-a-row passed in that run.
- `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
  pytest -q` → `411 passed, 9 skipped in 65.89s`; the golden gate: `verdict: PASS (no metric below
  its baseline)`, every metric `1.000`.
- `docker compose exec ai ruff check .` → `All checks passed!`
- `docker compose exec ai ruff format --check .` → `131 files already formatted`
- `powershell -File ./scripts/check-drift.ps1` → `api MATCH`, `ai MATCH`, `worker MATCH`, no drift.

**issues**

- The completion is reasoning-dominated and noisy; a larger n would tighten the claim. The
  deterministic facts are the answer payload (−46 % chars) and the 35/35 line accuracy.
- The remaining reasoning is line **selection** (which line states each claim), not counting; it
  did not disappear, and the p4 direct samples (1943-5155 reasoning tokens) overlap p3's.
- The earlier report's p2 median was an arithmetic slip: **3118**, not 3268. The direction of every
  conclusion is unchanged.
- T-074 (a requirement listed twice must not be counted twice) is the manager's separate task; the
  model can still repeat a name and the matcher file list is not this task's.

**next**

- T-069 (re-record the golden dataset + the baseline) with p4 — it prices the remaining reasoning
  in latency.

## Manager review

### 2026-11-24 · manager s-20261124-1500 — T-068 verification — **rework**

- verdict: **rework** — the *direction* is right and the substance is delivered, but the brief's own
  open box (the token trade) is unmet for an **avoidable** reason: the model is asked to **count**
  lines when the code builds that very text. One item.
- checked: the diff, the suites, the golden gate, and the manager's own **measurement** of the JD
  call (four live runs) — which also surfaced a defect of its own (filed as T-074).

**What is right and must not be undone:**

- **The model never copies text.** The structured output has **no quote field** — the copy-paste
  failure class (the one that killed the user's PDF four times) is gone **by construction**, not by
  tolerance ✓.
- **The reference is a hint, not a citation.** `document_line_map` maps the model's copy's lines to
  the document's lines with `None` for the `[[section: ...]]` annotations, so a model that counts a
  label line anyway still lands on the right line, and a name that is not on the line it named is
  **searched for** in the document ✓ — the miscount is recoverable.
- **The completeness safety net.** A requirement the deterministic scan finds and the model omitted
  is **added from the document's own span and named** in `warnings` — a dropped requirement is a
  *missed gap*, and it cannot pass unnoticed ✓.
- **The answer shrank 46 %** ✓ and the repair pass still works for a bad turn ✓.

**The manager's measurement** (a realistic JD, four live runs, the ledger's own numbers):

```
run 1: output_tokens=4679   the answer=152 chars
run 2: output_tokens=4076   the answer=152 chars
run 3: output_tokens=4843   the answer=229 chars   <- the model listed every skill TWICE
run 4: output_tokens=4707   the answer=152 chars
the ledger's output_tokens: median 4693
```

**The ruling on the open box.** The worker reported the honest pair — the **answer** shrank 46 % but
the **total** output tokens did not (median 3268 → 3597, +10 %), because the model now *reasons
about line numbers* (reasoning tokens 1327 → 3385). The manager agrees the trade is **directionally
right** — correctness first, and the copy class is gone — but the cost is **avoidable**, and the
brief's own goal (one cheap, complete JD call) is not met while the model counts.

**The fix (one item): the code numbers the lines it shows.** The chain already **builds** the
document the model reads (`labelled_text(window.text)`), so it can number the JD's own lines and
leave the `[[section: ...]]` annotations out of the numbering — it knows which lines those are. The
model then **reads off** a number instead of **counting** one, which:
- removes the 2.5x reasoning growth (the thing that made the total go up),
- removes the miscount class entirely (the number cannot be off by one — it was read),
- makes the instruction *"count the document's own lines, and do NOT count the [[section: ...]]
  lines"* unnecessary (the numbering already excludes them), and
- makes the call **cheaper than p2** — no copying *and* no counting — which is the brief's actual
  goal.

The `line` field's description changes accordingly (*"the number beside the line"*), and the
measurement must then show the **total** output tokens **falling** against p2 on the same JD (the
worker already has p2's numbers for that JD — p2: 3964/1365/3780/2456).

**One defect the manager found while measuring, filed as T-074:** run 3's model listed all ten
skills **twice**, and the matcher does **not** de-duplicate the requirement side (the profile side
does — *"a skill listed twice is one skill, the first evidence wins"*). The report then says
*"matched 2 / missing 2"* for one matched skill and two requirements. The **ratio** the score uses is
unaffected (the numerator and the denominator double together), but the **display** is wrong and the
gap list repeats. p3's new emphasis — *"completeness matters more than brevity"* — may make the
repetition more likely. T-074 fixes the matcher; it is not this task's file list.

**Rework.** R1 (the code numbers the lines) - everything else in the commit is accepted and must not
be undone.

## Manager review (the rework)

### 2026-11-24 · manager s-20261124-1700 — T-068 verification (R1) — **accepted**

- verdict: **accepted** — R1 is closed: the code numbers the lines it shows, the model **reads** the
  number, and the call is now **cheaper than the old one** — and the numbered prompt is
  **byte-for-byte the document**.
- checked: the diff, the prompt's faithfulness, the cost (the manager's own four live runs on the
  same JD), the spans, the suites, the golden gate and the drift check.

**The prompt is faithful (the manager's check):**

```
strip_line_numbers(prompt) == the document:  True
   1 | We are hiring a Senior Backend Engineer to work on our payments platform.
   2 |
[[section: Responsibilities]]
```

The `[[section: ...]]` annotations carry **no number** and are not document lines ✓, so a model
cannot answer with one — and stripping the numbers and the annotations gives back the document
**byte for byte** ✓.

**The cost fell (the manager's four live runs, the same JD as the p3 measurement):**

| | the ledger's `output_tokens` |
|---|---|
| p3 (the model **counted** the lines) | 4679 / 4076 / 4843 / 4707 → median **4693** |
| **p4 (the code numbers them)** | 3046 / 3508 / 2898 / 4470 → median **3277** |

**−30 %** against the counting version, on the same JD and the same four-sample shape ✓. The
worker's own figure agrees on the direction and the shape: p2 median **3118** → p4 median **2687**
over 12 runs (−14 %), the answer payload 2297 → ~1200 chars, and the **prompt** grew by ~200
uncached input tokens while the **output** (which is what the clock is made of, per T-060) fell ✓.
The worker also **corrected an earlier arithmetic slip of their own** (the p2 median was 3118, not
3268) and reported the completion's spread (2060-4197) beside the median ✓.

**Every reference lands where it should (four live runs):**

```
run 1: output_tokens=3046  requirements=10  spans that do NOT carry their name: []
run 2: output_tokens=3508  requirements=10  spans that do NOT carry their name: []
run 3: output_tokens=2898  requirements=10  spans that do NOT carry their name: []
run 4: output_tokens=4470  requirements=17  spans that do NOT carry their name: []
```

(the reference is still a **hint**: the name is searched for when it is not on the line the model
named ✓.)

**And the manager's measurement saw the duplication defect again** — run 4's model listed all ten
skills **twice** (17 requirements for 10 skills). That is **T-074**, still open; the report's counts
would double for the repeated ones.

**The suites.** `tests/chains` → **96 passed** (no live flake in the manager's run) · ai **417
passed, 3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics
**1.000**).

**One note for the record:** the worker saw the **live CV extraction** test fail once in a full run
and pass alone (it passed in the manager's run too). That test exercises the **CV** chain's live
path — the years claim's code-side resolver — and its flakiness is the model's, not this task's.
The deterministic scan (T-064) is what removes that class; the switchover is still the manager's to
schedule.

**Accepted.** T-068 is done: the JD model never copies text, it **reads a line number the code
printed**, the span is the document's own words, a dropped requirement is added and named, and the
call is **cheaper than before**.


