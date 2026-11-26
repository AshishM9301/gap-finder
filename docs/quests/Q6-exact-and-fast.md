# Q6 · Exact & fast

- **status:** done for its own goal (2026-11-26) — **provably correct** ✓; **under a minute** ✗ is
  what Q7 measures. Every task verified. **The last piece is not in this quest any more**: the
  **switchover** (the live path uses the deterministic scan, no extraction call) and the **under a
  minute** line are **Q7's** (`docs/quests/Q7-local-model.md`, **T-081**). The quest is on
  **`feature/q6-exact-and-fast`**; **Q7 is on `feature/q7-local-model`**, cut from this HEAD.
- **goal:** the report must be **provably correct** and arrive in **under a minute**. Every claim
  carries a span the code found; anything the analysis cannot see must be **said**, never silently
  turned into a gap.

## Why this quest exists

Three findings from the planning pass on 2026-11-18. **Every number below is an estimate until
`T-060` measures the real ones.**

**1 · The five minutes are decode, not work.** An analysis is 3–4 model calls — extract the
profile, extract the JD's requirements, write the narrative, critique — at `reasoning_effort=high`,
and each answers in ~30–120 s. The document is 12 000 characters, about 3 000 tokens: roughly **1 % of
a call**. Splitting the document, chunking it or embedding it does not move the clock — **the number
of reasoning calls does.**

**2 · The model is copying text, and the whole verification machinery exists to catch the copies.**
The chain asks the model to quote the document "character for character". That is why the repo
carries a four-pass quote locator (exact → case-insensitive → folded → squeezed), a per-item
exclusion policy, a repair pass and a `warnings` channel: **all of it is there to catch the model's
copying mistakes.** A model that *names* the claim and code that *finds* the span cannot make the
mistake — the evidence is exact by construction, and the T-047/T-050 failure class disappears instead
of shrinking.

**3 · Two silent false gaps live in the current design.**

- The extraction input is truncated at `profile_max_chars = 12000`. The tail of a long CV is **never
  extracted** → the skill is invisible → the report says "gap" → and the only hint is a
  `document_truncated` warning.
- The catalogue's alias coverage is ~90 % on common CV terms. Today the model's semantic
  understanding absorbs the missing 10 %. Take the model away and the same 10 % become **false
  gaps** — the user is told to learn skills they already have.

## The rule this quest obeys

> **Discovery needs completeness; retrieval optimises for relevance. Never let a retriever decide
> what a gap is.**

And: **the score stays in code** (`AD-006`). This quest changes *what the model reads* and *what the
code concludes*. It does not move the score into the model, and it does not change the matcher, the
scorer, the bands or the gate's six checks.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-060 | The baseline and the coverage gate (measure; the go/no-go) | done | none |
| T-061 | Boilerplate removal in the parser | done | none |
| T-062 | Section detection and labels | done | T-061 |
| T-063 | The span budget: no more silent truncation | done | none |
| T-064 | The deterministic scan: skills, certs, years, levels, with exact spans | done | T-062, T-063 |
| T-065 | The JD-driven vocabulary: a false gap cannot happen | done | T-064 |
| T-066 | The ambiguity triage and the judgement call | done | T-064 |
| T-073 | The report says how strongly a match is supported | done | T-066 |
| T-067 | The flag reconciliation: two signals, one verdict | done | T-068 |
| T-068 | One structured JD call: the complete requirement list | done | T-064 |
| T-074 | A requirement listed twice must not be counted twice | done | T-065 |
| T-075 | A certification's evidence must carry its date | done | T-064 |
| T-076 | A certification's issuer must not become a skill | done | T-064 |
| T-077 | A certification we cannot name must be named, never counted as held | done | T-064, T-065 |
| T-078 | The scan's glue must produce a name the catalogue can resolve | done | T-064 |
| T-079 | An input we do not have may not raise the score | done | T-064 |
| T-080 | The report must not claim a seniority it did not read | done | T-079 |
| T-069 | The re-recorded golden dataset and the baseline | done | T-075…T-079 |
| T-070 | The honest ops page and the loader | done | T-064 |
| T-071 | The fast path: the narrative, `manager_fast`, the critique | done | T-068 |
| T-072 | The page must say what was not read | done | T-063 |

## Acceptance

- A resume-shaped document - wrapped PDF lines, an em dash, letter-spaced headings, a job title that
  could be mistaken for a skill, one skill outside the catalogue, and **30 000 characters** of text -
  produces a report in which **every claim is inside its own span**, **no requirement is a false
  gap**, and the run **finished in under 60 seconds**. *(The **under-60-seconds** part, and the
  switchover that makes it provider-free, are Q7's — T-081.)*
- `llm_calls` for that run shows **no extraction call**, and the measured per-step latency accounts
  for the whole wall clock. *(The run needs no provider at all once the switchover lands — that
  switchover, and the timing, are Q7's; see `docs/quests/Q7-local-model.md`.)*
- The golden gate's six metrics are re-taken against the scan output, and the baseline change is a
  **documented decision** (`docs/EVAL.md` §5), not a silent bump.
- The catalogue coverage gate is in CI and **fails** when a common CV term stops resolving.
- The score, its six factors and its three bands are **unchanged** - the same code, the same
  weights, the same formula, and `tests/scoring/test_scoring.py` still parses the formula out of
  `docs/PLAN.md` §5 and refuses drift.

## Notes

- **The privacy promise is load-bearing and unchanged.** Nothing is retained; the scan's
  intermediate state is PII-free; any cache is keyed by `(session_id, document_id, sha256)` and is
  purged with the session.
- **The golden gate replays recorded output.** It never re-runs a chain, so it is **blind** to a
  change in what the chains are fed. `T-069` re-records the fixtures; until it lands, **no change
  to the extraction input is protected by CI**.
- **The retrieval path stays parked.** It needs an embedding provider that does not exist
  (`AD-007b`), and the core of this quest does not need one. See
  [`docs/research/06-the-splitter-and-rag-recall.md`](../research/06-the-splitter-and-rag-recall.md).
- **`unmapped` is a real limit.** A term neither the catalogue nor the JD knows cannot be found by
  any scan. The honest line stays: *"N skills in your resume are outside our catalogue of 350 — we
  can't score them."*
- **Do not widen the scope.** If a task needs more work, write it in the report and stop; the
  manager re-splits.

### The baseline (T-060, 2026-11-18) — measured, not estimated

Two real analyses of a ~2 300-character synthetic CV on the dev stack, read out of `llm_calls` by
`scripts/measure_extraction.py` (the same aggregate the ops page uses):

- **wall clock**: mean **4m 32s**, p95 **4m 53s** (min 4m 08s, max 4m 56s). The ~5-minute estimate
  was right.
- **per step**: `extract_profile` 163 s mean / 180 s p95 = **60.0 %** of the wall clock;
  `extract_requirements` 103 s / 108 s = **37.9 %**; `narrative` 3.4 s / 4.1 s = **1.2 %**.
- **model time per job: 4m 30s = 99.1 % of the wall clock.** Finding 1 is confirmed by measurement:
  the clock is decode, not work. Two extraction calls are 98 % of the run, and the document is a
  rounding error — splitting, chunking or embedding it cannot move the number.
- **three calls, not four**: the critic runs only when a judge model is configured (`AI_JUDGE_*` is
  empty here), so T-071's critique is not part of this baseline.
- **the ledger empties itself** — `llm_calls` rows are deleted with their session (the privacy
  promise) — so the numbers live here and in `docs/EVAL.md` §10; re-taking them needs a fresh
  analysis, not a stored file.

### The go/no-go, stated explicitly

- **Latency — go.** 99.1 % of the clock is model time, so the lever is the **number of reasoning
  calls**, which is what this quest's tasks change. The number to beat is the same script's baseline:
  p95 **4m 53s** today; the acceptance target is **one analysis in under 60 s**, measured with
  `scripts/measure_extraction.py`.
- **Catalogue coverage — go.** The gate is **≥ 97 % of the corpus's skill terms resolve** with
  **zero undocumented misses** (`apps/ai/tests/catalog/test_coverage.py`). Measured today:
  **350/350 = 100.0 %** over a 381-term corpus (raw share 91.9 %, 31 documented deliberate misses).
  A drop below 97 %, or a single undocumented miss, stops the quest until the catalogue is fixed —
  because with the model's understanding removed from the scan, every unnameable term becomes a
  **false gap**.

### The scan's evidence must carry its context (T-069's blocker, 2026-11-24)

The re-record of the golden dataset is where the scan's **real** shape showed up. Replaying the
gate over the scan's output **fails** — `label_agreement` 0.682, `checks_agreement` 0.864, **9 of
the 22 pairs** disagree — and the cause is a single thing: **the scan emits the matched term as
the evidence**. The term is the right thing to show a reader; it is the **wrong** thing to feed a
checker. Everything downstream needs the evidence to carry its **context**, and it does not:

| what is lost | what it costs | brief |
|---|---|---|
| the **year** next to a certification | `freshness` can never see it → **every** held certification fails → `low_confidence` on every report that holds one | **T-075** |
| the **issuer's** own words | an issuer becomes a **phantom skill** → a false gap | **T-076** |
| a **certification the catalogue cannot name** | it vanishes → the gate reads "met" → the score goes **up** → the report says the user is ready about something nobody looked at | **T-077** |
| a **name the canonicaliser can resolve** | "REST APIs" → a false gap *and* an unmapped question | **T-078** |
| the **seniority input** (`roles` is empty by T-064's deliberate rule) | the penalty vanishes → the score goes **up** | **T-079** |

**Two rulings that shape the rest of the quest.**

- **The conservative direction wins.** The gate stays **binary** and the formula does not change
  (`AD-006`), but **an input the analysis does not have may never raise the score** and **an
  unverified certification is never counted as held**. A gap report may understate readiness; it
  may not overstate it.
- **A hand label that the document's own text contradicts may be corrected** — with every
  correction **named in the baseline's decision block**. "The labels are the truth" cannot be kept
  literally, and pretending otherwise only protects a label from the evidence.
- **The scan does not know which side it is reading.** A **job description** and a **resume** are
  read by the same function, and the same words mean different things in them: the vendor inside a
  certification's name is part of the **credential's name** on the requirement side (not a skill the
  JD asks for) and **evidence the candidate uses the technology** on the profile side (holding the
  AWS certification *is* AWS experience). Any rule the scan applies to both sides is wrong on one of
  them — and the false gap it creates is the class this quest exists to remove.

### The re-record (T-069, 2026-11-25) — the gate measures the scan now

The gate replays **fixtures**, so it was blind to everything this quest changed. It now measures the
**scan's own output** (`golden-v2`), and the chains' old recording stays as the **contract** for the
deterministic surface, pinned by fingerprint:

| metric | golden-v1 (the chains) | golden-v2 (the scan) |
|---|---|---|
| match_recall | 1.000 | **1.000** |
| match_precision | 1.000 | **1.000** |
| citation_correctness | 1.000 | **1.000** |
| label_agreement | 1.000 | **0.909** (20/22) |
| checks_agreement | 1.000 | **1.000** |
| score_stability | 1.000 | **1.000** |

The **0.909** is the honest floor: pairs **05** and **22** are the known `unmapped` limit — the scan
cannot see a phrase outside the catalogue, the labels keep the question, and the labels were **not**
weakened to hide it. The three **label corrections** (04, 15, 21) are named in the baseline's
decision block, and a test proves they are the only ones that moved. The baseline's move is a
**documented decision** (`docs/EVAL.md` §5), not a number to bump ✓.
