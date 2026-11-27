# BACKLOG

Raw ideas. **The manager** owns this file. A one-liner here is not a task — a task is a file in
`docs/tasks/`. Promote an idea into a quest/task when it is worth doing.

## Product

- [ ] Let the user paste a JD as well as upload it (already in the v1 scope — keep it visible here until Q1 ships)
- [ ] Show the extracted profile and let the user **correct it** before matching runs
- [ ] Side-by-side diff of two analyses of the same document with different prompts (the replay endpoint exists for the AI team; expose it)
- [ ] Compare two JDs and show which one fits better
- [ ] Export the report as PDF (v1 ships Markdown + JSON)
- [ ] Multi-document input: resume + portfolio + certificates in one analysis
- [ ] "Rewrite this bullet point to include the missing skill" — a targeted resume rewriter
- [ ] Salary / seniority read for the matched role
- [ ] A "what would move the score by 5 points" explainer

## Accounts & credits (parked — the owner will decide the details)

- [ ] Login: email/password, Google, GitHub, or a magic link?
- [ ] 10 free credits on signup — what is one credit?
- [ ] Do free credits reset monthly, or are they one-off?
- [ ] Bring-your-own-key: which providers can a user bring? Where are the keys stored?
- [ ] Show the user which model produced their analysis
- [ ] What happens at zero credits?

## AI quality

- [ ] Embeddings — pick a provider (no MiniMax/DeepSeek embeddings available on our APIs)
- [ ] **The embedding dimension is frozen at 1536** by the `chunks` migration, and
      `AI_EMBEDDING_DIM` says 1536 too. They agree today, but a **committed migration is frozen** —
      changing the env var alone would make the code and the column disagree. A new dimension needs
      a **new revision** (found during T-022, 2026-11-09).
- [ ] Live course / certification search (needs a search API key) — T-044
- [ ] A second judge model to cross-check the critic
- [ ] Prompt A/B testing harness over the golden set
- [ ] Per-domain catalogue packs (nursing, law, teaching, finance)

## Privacy

- [ ] **LangSmith is installed** — it comes with `langchain` and can ship every prompt and model
      call to a cloud service. It is inactive by default, and the compose file now pins
      `LANGCHAIN_TRACING_V2=false` / `LANGSMITH_TRACING=false` for the ai service. Keep it that way:
      nothing may leave this machine (found during T-020, 2026-11-08).
- [ ] **Phone numbers are not redacted** — LangChain's PII detectors cover the email, the IP, the
      credit card, the MAC address and the URL, but not the phone number. Add a custom detector
      before a phone number can reach a provider (found during T-020, 2026-11-08).
- [ ] **Person names need an explicit list** — there is no generic name detector, so the caller
      passes `redact_names`. The extracted profile (T-024) must supply them, and the JD's names must
      be handled too.
- [ ] **A failed provider call that still cost money is not in the ledger** — the fallback path
      records one row per logical call (the fallback model), so the audit row's cost sum
      under-counts a failed primary. Deliberate (the sums must stay arithmetic); revisit if the
      providers start charging for failures (found during T-020, 2026-11-08).

## Infra

- [ ] Move to a server: prod compose overlay + a runbook (T-045)
- [ ] Object storage when the server's disk becomes the bottleneck (AD-006c)
- [ ] Rate limits per session and per IP
- [ ] A nightly "the report is stale, re-run it" check for long-lived sessions
- [ ] **A transient provider error should be retried with backoff, not converted to a failed
      analysis after one pass** — the chains' repair pass is for a *bad turn*, not for a transport
      error. The manager saw three live tests fail with `APIStatusError` (0 tokens, ~0.5 s) while a
      direct call on the same role answered `ok` a moment later — an intermittent gateway error under
      parallel load. A flaky gateway must not become a failed report (found during T-067, 2026-11-24).
- [ ] **The heading test misses the spellings a job description really uses** — `looks_like_heading`
      accepts **all caps** or **every word capitalised**, so *"Nice to have:"* is **not** a heading
      (but *"NICE TO HAVE:"* and *"Nice to Have:"* are). The cost is not only the missing section
      label the model gets: T-067's flag scan reads the heading above a requirement, so a JD that
      writes *"Nice to have:"* gets the requirement under it read as **required** (found during T-067,
      2026-11-24). A colon-ended line is the usual way a JD writes a label.
- [ ] **The provider's account has no credit left** - OpenRouter reports `total_credits: 20` and
      `total_usage: 20.0034` (the balance is **zero**), so **every** live provider call now returns
      **HTTP 402** *"This request requires more credits, or fewer max_tokens"*. The ai suite's live
      tests fail on that (5 failed, 429 passed, 2 skipped) and a real analysis cannot run end to end
      until the account is topped up. Nothing in the code is broken - the offline suite is green
      (427 passed, 9 skipped). The owner has to add credit (found during T-075's verification,
      2026-11-24).
- [ ] **The provider layer never caps `max_tokens`** - OpenRouter then defaults it to the model's
      full context window (131072 for the manager role) and **refuses** the call when the balance
      covers less ("you can only afford 65516"). An explicit, modest cap would let a small balance
      still run an analysis; today a thin balance fails every call (found during T-075's verification,
      2026-11-24).
- [ ] **An unknown years input gets the benefit of the doubt** — the scorer's years rule resolves
      `years_evidence is None` to `experience_delta = 0.0` (par), so a candidate whose years we
      could not read scores **10 points higher** than one with the same years stated. That is the
      opposite of the seniority rule (T-079: an absent input degrades to the worst case). The branch
      is **unreachable today** (`CandidateProfile.years` is required, and the scan refuses a document
      that states no years), so it is only a trap for the day it becomes reachable (found during
      T-079's verification, 2026-11-25).
- [ ] **The Markdown download prints the truncation lines raw, under the wrong heading** — the api's
      `_to_markdown` lists **every** warning under *"Claims we could not support"*, so a cut document
      reads as `document_truncated:1200` under a heading about claims. The **page** now separates the
      two facts and says them in plain words (T-072); the **file** does not, and the two surfaces
      drift in wording even though they carry the same fact. The api's app code was out of T-072's
      scope by the manager's own ruling, made without reading the builder (found during T-072's
      verification, 2026-11-26).
- [ ] **The generated api types are stale** — `apps/web/src/lib/api/types.ts` comes from
      `pnpm api:types` (the live OpenAPI spec) but was last generated before the jobs endpoints
      existed: it knows neither `/api/v1/jobs` nor the report endpoints, so the web hand-writes
      those types in `client.ts`. Regenerate it (and make CI check it) before the two drift
      (found during T-046, 2026-11-16).
- [ ] **A failed list request shows the empty state** — `PreviousAnalyses` renders "No analyses
      yet." when `GET /api/v1/jobs` fails (a dead session), not only when the session really has no
      analyses. The report view beside it does say "This analysis could not be loaded.", so the two
      halves disagree. Pre-existing, not T-046's doing (found during T-046, 2026-11-16).
- [ ] **eslint 10** — we are pinned to `9.39.5` because `eslint-config-next 16.4.5` pulls plugins
      that cap their peer at `^9`. npm marks the 9.x line end-of-life. Revisit when
      `eslint-config-next` supports 10 (found during T-001, 2026-11-06).
- [ ] **The catalogue does not know a JD's phrasing** — a real React Native JD's requirements
      resolved to only **3 of 8** against the catalogue: *"React Native APIs"*, *"iOS design
      principles"* and *"code versioning tools"* are unmapped (the rows `react-native`, `ios` and
      `git` exist). The matcher is right — it never invents a match — so the fix is **aliases in
      `apps/ai/app/catalog/data.py`** (a seed change: re-seed, new fingerprint). Until then the
      requirements are invisible in the report (T-048).
- [ ] **The no-budget path of the lost-job sweeper leaves no log line** — it writes the row and
      the event (`error_class: "QueueLost"`), but both are deleted with the session, so after the
      user leaves there is no trace of the failure. The enqueue-failure path does log
      (`lost_job_requeue_failed job=… error_class=…`). One warning line would close it (found
      during T-052, 2026-11-17).
- [ ] **The ai test suite writes into the live dev database** — `apps/ai/tests/**` calls
      `create_job(db, …)` against `get_settings().database_url`, so every run leaves orphan rows
      (the `jobs` table held **130** `queued` rows whose sessions were gone). Point the suite at a
      scratch database, or roll the rows back.
- [x] ~~**The prod release may have the same stale-container trap as dev**~~ — fixed in T-051's
      rework: `scripts/release.ps1` now force-recreates the services it builds (`api ai worker web`)
      and runs the drift check against the **prod** overlay (`check-drift.ps1 -ComposeFile … -EnvFile
      …`) before it reports success.

- [ ] **T-083 follow-ups (noted, not scoped)**: (a) bound concurrent **late passes** - the detached
  tasks are not limited by arq's `max_jobs`, so a burst of finished jobs can run several polishes at
  once (cost is bounded by the model timeout; a semaphore would cap it); (b) **graceful shutdown** -
  a worker shutdown currently cancels an in-flight late pass (`apps/ai/app/worker.py` `on_shutdown`
  is not in T-083's file list); `drain_late_checks()` already exists and could drain it. The report
  is already served and the pass is optional, so neither breaks a promise.
- [ ] **`test_a_long_handler_keeps_its_lease` still flakes under DB saturation** - T-083's conditional
  `UPDATE ... WHERE status='running'` fixes the known root cause (a beat resurrecting a lease on a
  done job, `lease_until` not `None` after `done`), and the assertion was **not** loosened. Measured
  by the manager: **1 failure in 16 under 3x concurrent full-suite load**, on
  `assert seen["lease"] is not None`, while **64+/64 standalone**, **12/12 with one concurrent full
  suite**, **8/8 concurrent** pass. Under saturation a heartbeat beat can be late or missed; the
  assertion requires a beat to land inside a 1.7 s window. Do not loosen it (the brief says so).

