# T-051 · The stale worker image (the unblock and the guards)

- status: done
- quest: Q5
- depends: T-047, T-050
- owner: -
- updated: 2026-11-17 16:00
- files: scripts/dev.ps1, scripts/release.ps1, scripts/check-drift.ps1, scripts/check_drift.py, .github/workflows/ci.yml, apps/ai/app/queue/processor.py, apps/ai/app/worker.py, apps/ai/app/core/logging.py, apps/ai/tests/queue/test_pipeline.py, apps/api/app/main.py, apps/api/tests/test_database_unavailable.py, docs/tasks/T-051-the-stale-worker-image.md, docs/tasks/README.md, docs/quests/Q5-truth-and-clarity.md, docs/RUNBOOK.md, docs/BACKLOG.md

## Goal

**The running code is the repository's code, and a failure leaves a trace.**

On 2026-11-17 a user's PDF resume died with *"The model cited evidence that is not in the document."*
and the cause was not the document, the model, the key or the JD: the **queue worker was running an
image built before the T-047/T-050 fixes**, while the `ai` container had them. Compose keys a
`build:` service on the image **name**, not on its content, so `docker compose up -d` left the old
container - and the old code - running. This task unblocks the user, makes the stale container
**impossible to miss**, and makes the next failure diagnosable.

## Context you need

- **The proof** (the manager's own diagnosis, 2026-11-17): `apps/ai/app/chains/support.py` in the
  worker container had **no** `resolve_years` and **no** `exclusion_warning`, and
  `apps/ai/app/prompts/profile.py` was **`p1`** (the *"Normalise skill names"* prompt); the `ai`
  container and the repository were **`p2`**. `docker compose images` showed the worker on an
  untagged `<none>` image. `docker compose up -d --dry-run` said *"Container gap-finder-worker-1
  Running"* - it would not replace it.
- **The old code's failure mode**: `apps/ai/app/chains/profile.py` built the profile with list
  comprehensions, so the **first** item whose quote did not locate killed the whole analysis. The
  user's PDF (a text layer that puts every run on its own line) produced **seven** such quotes.
- **T-047's and T-050's fixes are already in the repository and in the `ai` container** - the worker
  was simply never rebuilt.
- The two services share one build context (`apps/ai`), so their images must carry the same source.

## Done when

- [x] the **worker runs the fixed code** →
      `docker compose exec -T worker python -c "import app.prompts.profile as p; import app.chains.support as s; print(p.PROFILE_PROMPT_VERSION, hasattr(s,'resolve_years'), hasattr(s,'exclusion_warning'))"`
      → **`p2 True True`**
- [x] **the drift check exists and passes** →
      `powershell -NoProfile -File scripts/check-drift.ps1` → three `MATCH` lines and
      *"no drift: every service runs the repository's code."*, **exit 0**
- [x] **the drift check fails when the code moves** →
      `Set-Content apps/ai/app/_probe.py` → the check **exits 1** and names the service; remove the
      file → **exit 0** again
- [x] **the sanctioned start-up path cannot leave a stale container** → `scripts/dev.ps1` recreates
      the application services and runs the drift check; `./scripts/dev.ps1` → the six services up and
      *"no drift"*, **exit 0**
- [x] **a failed job leaves a trace** → `apps/ai/app/queue/processor.py` logs the error **class** and
      the **step** **in the rendered line** (`analysis_failed job=… step=extract_profile
      error_class=EvidenceError`, and the same facts as extras); the worker process installs the
      project's formatter (`apps/ai/app/worker.py`'s `on_startup`), so the JSON line is what the log
      shows; the message never reaches the log →
      `docker compose exec -T ai pytest -q tests/queue/test_pipeline.py` → **6 passed** (the test
      asserts the **rendered** line under `JsonFormatter` *and* under a plain `%(message)s`
      formatter) · **live**: a real failed job's worker log carries the job id, the step and the
      class, and not the reason text
- [x] **a database that is not ready is a 503, not a 500** →
      `docker compose exec -T api pytest -q tests/test_database_unavailable.py` → **3 passed**, and
      **live**: postgres stopped → `POST /api/v1/session` and `POST /api/v1/documents` both answer
      **503** `{"error":{"code":"service_unavailable","message":"The database is not ready. Try again
      in a moment."}}` → postgres back → **200**
- [x] the suites are green → `docker compose exec -T api pytest -q` → **85 passed** ·
      `docker compose exec -T ai pytest -q` → **314 passed, 3 skipped** (the golden gate prints
      *"verdict: PASS (no metric below its baseline)"*) ·
      `docker compose exec -T api ruff check .` → `All checks passed!` ·
      `docker compose exec -T ai ruff check .` + `ruff format --check .` → clean
- [x] **the user's own document analyses end to end** → the PDF + the JD through the real API →
      `extract_profile` → `extract_requirements` → **`done`**, score **63.0**, band **moderate**,
      a report payload of 3 565 bytes

## Files you may touch

- `scripts/dev.ps1` (the recreate + the drift check)
- `scripts/check-drift.ps1`, `scripts/check_drift.py` (new)
- `apps/ai/app/queue/processor.py`, `apps/ai/app/core/logging.py` (the failure line + the allow-list)
- `apps/ai/tests/queue/test_pipeline.py` (the failure-line test)
- `apps/api/app/main.py` (the 503 envelope)
- `apps/api/tests/test_database_unavailable.py` (new)

## Do not touch

- `apps/ai/app/chains/**` - the chain is right; the container was wrong.
- `apps/ai/app/scoring/**`, `apps/ai/app/matching/**`, `apps/ai/app/catalog/**` - not this task.
- `apps/web/**` - the report page is not this task's business.
- The pinned dependency versions.
- `data/**` - the runtime's, and it holds user data.

## Notes / gotchas

- **A rebuild alone is not enough.** `docker compose build` moves the *tag*; the running container
  keeps the old image. `docker compose up -d --force-recreate <service>` is what replaces it.
- **`docker compose up -d` does not recreate a `build:` service when the image content changes** -
  the service has no `image:` key, so compose keys the container on the generated *name*. This is the
  whole bug.
- **The `ai` and the `worker` share one build context** (`apps/ai`) - so their images must carry the
  same source. The drift check compares them: one rebuilt and the other not is caught.
- **The hash covers every `*.py` file**, keyed by its path relative to the service root, so
  `app/chains/profile.py` is the same key in the repository (`apps/ai`) and in the image (`/app`).
  `__pycache__`, `.pytest_cache`, `.ruff_cache` and `.venv` are ignored.
- **The image's `Created` timestamp is not a freshness signal** - BuildKit reuses cached layers, so a
  fresh build can carry an old timestamp. The check compares **content**, never timestamps.
- **`docker compose run` needs `--no-deps`** or it starts postgres and redis.
- The api's `DBAPIError` handler answers **503** with the project's envelope. The health endpoint
  already reports `db: down`; this is the request path agreeing with it.

## Research notes

- The user's failure, 2026-11-17, job `1a6fae96-cbe5-49d2-afa6-39dd495d6423`: two `llm_calls` rows,
  both `EvidenceError`, input **853** / **896** tokens - the same input counts the manager recorded
  for the same PDF on 2026-11-16 (`docs/tasks/T-050-the-years-claim-must-not-kill-the-analysis.md`,
  "Research notes"). The same document, the same failure, a day later: the fix was in the repository
  the whole time and the container never saw it.
- The old code's seven rejected quotes were all **one line**: the PDF's text layer puts every run on
  its own line, so a one-line quote is not a substring. The fix is the folded/squeezed locator
  (T-047/T-050), which the worker container did not have.
- The failure's evidence was deleted with the session (`POST /session/end` takes the row, the events,
  the artefacts and the ledger rows). Without the log line added here, the next failure would again
  be undiagnosable.

## Work log

- 2026-11-17 s-20261117-0830: rebuilt the worker image and recreated the container (the unblock),
  then added the guards: the drift check, the dev script's recreate, the failure log line and the
  api's 503 envelope.
- 2026-11-17 s-20261117-1059: re-claimed after the manager's rework. The worker installs the JSON
  formatter (`on_startup`) and the failure message carries the facts; the test asserts the rendered
  line; the prod release force-recreates and runs the drift check against the prod overlay.

## Report

### 2026-11-17 · worker s-20261117-0830

- **changed**
  - `scripts/check_drift.py` (new) - hashes a service's source tree (every `*.py`, keyed by the
    path relative to the root). `--root` prints one hash; `--repo`/`--image` compares two.
  - `scripts/check-drift.ps1` (new) - three questions: the **repository** vs the **running
    container**, the **repository** vs the **image**, and the **`ai`** vs the **`worker`** (one build
    context, so one code). Exit 1 with the offending service named.
  - `scripts/dev.ps1` - the application services are now recreated explicitly
    (`--force-recreate`), postgres and redis are not, and the drift check runs at the end of the
    start-up: a stack on stale code is a **failed start-up**, not a silent one.
  - `apps/ai/app/queue/processor.py` - a failed job logs `analysis_failed` with the job id, the step
    and the error **class**. `apps/ai/app/core/logging.py` - `job_id`, `step` and `error_class` joined
    the allow-list (the message never does).
  - `apps/api/app/main.py` - a `DBAPIError` (or a `ConnectionError` / `socket.gaierror`) now answers
    **503** with the error envelope and a sentence, instead of a raw 500.
  - tests: `apps/api/tests/test_database_unavailable.py` (new, 2 tests),
    `apps/ai/tests/queue/test_pipeline.py` (+1).

- **verified** (the real output)
  - the worker's fingerprint: `p2 True True` (it was `p1 False False`)
  - `scripts/check-drift.ps1` → `api 038223bc… MATCH`, `ai fda2c41a… MATCH`, `worker fda2c41a… MATCH`
    → *"no drift"*, **exit 0**
  - the negative test: a probe file in `apps/ai/app` → **exit 1** with
    *"the running container is NOT the repository's code"*; the file removed → **exit 0**
  - `docker compose exec -T api pytest -q` → **85 passed** · `docker compose exec -T ai pytest -q` →
    **314 passed, 3 skipped** (the golden gate: *"verdict: PASS (no metric below its baseline)"*) ·
    ruff clean in both
  - `docker compose exec -T ai pytest -q tests/queue/test_pipeline.py` → **6 passed** ·
    `… api pytest -q tests/test_database_unavailable.py` → **3 passed**
  - **the 503, proved live**: `docker compose stop postgres` → `POST /api/v1/session` → **503**
    `{"error":{"code":"service_unavailable","message":"The database is not ready. Try again in a
    moment."}}` → the same for `POST /api/v1/documents` (the call that answered a raw 500 on the
    day) → postgres back → **200**
  - **the user's own PDF + JD, end to end through the real API**: `extract_profile` (35 %) →
    `extract_requirements` (65 %) → **`done`** at 100 % in **3 m 05 s**, **score 63.0, band
    moderate**, a 3 565-byte report payload. Before the fix the same document failed twice with
    *"The model cited evidence that is not in the document."*
  - `./scripts/dev.ps1` → the six services up, **exit 0**, and the drift check green inside it

- **issues**
  - **The first 503 fix was not enough, and the live proof said so.** Catching SQLAlchemy's
    `DBAPIError` is not the same as catching "the database is gone": with postgres *stopped* the
    driver raised a bare **`socket.gaierror`** (its name did not resolve), and the request still
    answered **500**. The handler now catches `DBAPIError`, `ConnectionError` and `socket.gaierror`,
    and there is a test for the second shape. **The unit test passed while the live behaviour was
    wrong** — the live proof is what caught it.
  - **`docker compose up -d` still does not replace a stale container on its own.** The dev script
    and the drift check now cover it; the prod release (`scripts/release.ps1`) has to be checked -
    it is not in this task's file list and was not touched. Filed in the backlog.
  - **The catalogue does not know the JD's phrasing**: *"React Native APIs"*, *"iOS design
    principles"* and *"code versioning tools"* land in the `unmapped` bucket, and that bucket is
    dropped from the payload (T-048). The user's report therefore shows 3 of 8 requirements
    resolved. Filed in the backlog.
  - **The ai test suite writes into the live dev database** (the `jobs` table holds 130 orphan
    `queued` rows from earlier test runs). Filed in the backlog.
  - **The CI step is unproven**: the workflow runs on ubuntu and the drift check's PowerShell
    wrapper is Windows-only, so CI uses the Python script directly (`cat … | docker compose run … |
    grep … | cut …`). The commands were verified one by one here, **not** on a Linux runner.

- **next**: **T-048** (the `unmapped` bucket and the excluded claims must reach the page) and
  **T-052** (a job whose queue message is lost can hang forever).

### 2026-11-17 · worker s-20261117-1059 — the failure line renders (rework)

- **the defect** — the worker's `analysis_failed` line rendered as **one word**. The extras were
  right (`job_id`, `step`, `error_class` in the allow-list, set on the record) but `configure_logging`
  was only called in `app/main.py` — the FastAPI app — and the worker is a **separate process**
  (`arq app.worker.WorkerSettings`), so arq's default formatter printed `record.getMessage()` and
  nothing else. My test asserted the **record's attributes**, so it passed; the operator's line was
  empty. The same trap as the 503 (the unit test passed while the live behaviour was wrong).
- **changed**
  - `apps/ai/app/worker.py` — `install_logging()` is the worker's `on_startup` (arq 0.28 takes **one**
    coroutine there, not a list — the first attempt used a list and crash-looped the worker, caught by
    `docker compose logs worker`): it calls `configure_logging(get_settings().log_level)` and stops
    `arq`'s own logger from propagating, so every line appears once (arq's trace in arq's format, ours
    as JSON).
  - `apps/ai/app/queue/processor.py` — the failure **message** now carries the facts as well as the
    extras: `analysis_failed job=<id> step=<step> error_class=<Class>`. A formatter that drops extras
    (arq's default) can no longer hide them, and the line is greppable either way. The reason text
    never enters it.
  - `apps/ai/tests/queue/test_pipeline.py` — the test asserts the **rendered line**, not the record:
    `json.loads(JsonFormatter().format(record))` must carry the exact message with the job id, the
    step and the class (and the `step`/`error_class`/`job_id` keys), and a plain
    `logging.Formatter("%(message)s")` must still show the three facts. The reason text and the
    document marker are absent from both.
  - `scripts/check-drift.ps1` — `-ComposeFile` and `-EnvFile` (the prod overlay is a different
    project with its own env); the compose prefix is built once, and the call sites no longer repeat
    `compose` (my first edit did, which made every hash fail — the check caught its own bug against
    the running stack).
  - `scripts/release.ps1` — **the production trap, closed**: the release force-recreates the four
    services it builds (`api ai worker web`; postgres and redis keep their data), then runs the drift
    check **against the prod overlay** and fails the release if a service is not the repository's
    code.
  - `docs/RUNBOOK.md` — §3 gained the force-recreate and the drift check as release steps; §7 gained
    the stale-container failure mode.
  - `docs/BACKLOG.md` — the "prod release may have the same trap" item is closed (it was the
    manager's own widening).
- **verified** (real output)
  - `./scripts/check-drift.ps1` → `api 8fd1810c… MATCH`, `ai 60d9c4c4… MATCH`,
    `worker 60d9c4c4… MATCH` → *"no drift: every service runs the repository's code."*, exit 0.
    **It also caught my own mistake mid-task**: after rebuilding `ai` I had only recreated the
    worker, and the check failed with *"the running container is NOT the repository's code"* — which
    is exactly the drift it exists to find.
  - `docker compose exec -T ai pytest -q tests/queue/test_pipeline.py` → **6 passed**;
    `… ai pytest -q` → **312 passed, 9 skipped**; `… api pytest -q` → **86 passed**; ruff clean in
    both (130 / 53 files formatted).
  - **live — a real failed job on the dev stack** (a document with no text), the worker's own log:
    ```
    worker-1 | {"ts": "2026-11-17T05:25:08+0000", "level": "WARNING", "logger": "app.queue.processor",
      "message": "analysis_failed job=3108b10c-… step=extract_profile error_class=ProfileExtractionError",
      "request_id": "-", "job_id": "3108b10c-…", "step": "extract_profile",
      "error_class": "ProfileExtractionError"}
    ```
    The job id, the step and the class are in the **rendered** line (before: `analysis_failed`, one
    word); the reason ("The document has no text to profile.") is not.
  - **live — the production release path** (`release.ps1 -EnvFile <prod env> -SkipBuild` on the prod
    overlay, fresh volumes): pre-flight → TCP wait → api `0002 (head)` → ai `0006 (head)` → seed
    `350 rows` ×2 → **"start the stack (recreating the services this release builds)"** (all four
    containers created seconds earlier) → **"check that every service runs the repository's code
    (drift)"** → three `MATCH` lines, ai == worker → **`release-exit=0`**; the prod stack torn down
    with `down -v` afterwards.
- **issues**
  - **arq 0.28 takes a single `on_startup` coroutine**, not a list: the first attempt crash-looped the
    worker (`TypeError: 'list' object is not callable`). The comment in `worker.py` says so.
  - **The drift check needs the right compose file**: it defaulted to the dev overlay, so the prod
    release passes `-ComposeFile docker-compose.prod.yml -EnvFile <env>`. `scripts/release.ps1` is
    now in this task's scope, as the manager widened it.
  - **`node`/`compose` duplication is gone**: arq's trace stays in arq's format (`arq.worker`
    propagation off) and our lines are JSON — one line each.
  - The api's 503, the drift check's content hash and the dev script are accepted and unchanged.

- **next:** **T-052** (a job whose queue message is lost can hang forever) is the remaining Q5 item.


## Blocker

## Manager diagnosis

## Manager review

### 2026-11-17 · manager s-20261117-1600 — T-051 verification (the rework) — **accepted**

- verdict: **accepted** — the failure line now **renders** its facts, the test proves it the way the
  user reads it, and the production release can no longer ship a stale container.
- checked: the diff, the rendered log line on a **real** failed job, the test, the drift check's
  **negative** case, and the whole **production release from fresh volumes**.

**The failure line, rendered (a real failed job, read out of the worker's log):**

```json
{"ts": "2026-11-17T05:33:18+0000", "level": "WARNING", "logger": "app.queue.processor",
 "message": "analysis_failed job=79af0257-1dfb-48ea-84f8-6566448944de step=extract_profile
             error_class=ProfileExtractionError",
 "request_id": "-", "job_id": "79af0257-…", "step": "extract_profile",
 "error_class": "ProfileExtractionError"}
```

**The job id, the step it died in (`extract_profile` — the *real* step, not the literal "failed")
and the error class**, in the message **and** in the extras, under the project's JSON formatter —
and the message alone carries them, so **no** formatter can hide them. The manager checked the leak
too: the reason (*"The document has no text to profile."*) is **not** in the line ✓.

**The test now asserts the rendered line**, under the project's formatter *and* under a plain
`%(message)s` one — the discipline this quest produced twice:

```python
payload = json.loads(JsonFormatter().format(record))
assert payload["message"] == f"analysis_failed job={…} step=extract_profile error_class=ProfileExtractionError"
plain = logging.Formatter("%(message)s").format(record)
assert "step=extract_profile" in plain
```

**The worker installs the formatter** (`on_startup = install_logging` in `app/worker.py` — arq 0.28
takes one coroutine, not a list) and keeps arq's own trace out of our stream.

**The production trap is closed** (the scope the manager widened, because my brief's file list
missed it): `scripts/release.ps1` now **force-recreates** the four services it builds and **runs the
drift check** against the prod overlay (`check-drift.ps1` gained `-ComposeFile` / `-EnvFile`). The
manager ran the whole prod release **from fresh volumes**:

```
== pre-flight → build → postgres/redis → api 0002 → ai 0006 → the seed twice
→ start the stack (recreating the services this release builds)
→ check that every service runs the repository's code (drift)
   api    8fd1810c…  MATCH
   ai     60d9c4c4…  MATCH
   worker 60d9c4c4…  MATCH
   no drift: every service runs the repository's code.
exit 0   (157 s)
```

**The drift check still fails when it should** — the manager proved it again with the reworked
script: a probe file → **exit 1**, naming `ai` and `worker` with both hashes → the file removed →
**exit 0** ✓.

**The suites:** the queue tests **6 passed** · ai **318 passed, 3 skipped** · api **86 passed** ·
ruff clean in both ✓.

**Accepted.** T-051 is done. The chain's code now reaches the process that does the work, the
process says which job died where and with what class, and neither the dev script nor the
production release can leave a container behind that runs yesterday's code.

### 2026-11-17 · manager s-20261117-1200 — T-051 verification — **rework**

- verdict: **rework** — the unblock is real and the drift check is excellent, but **the box that
  makes the next failure diagnosable is not met**: the worker's log line renders as one word.
- checked: every box re-run, the drift check's **negative** case proved by hand, the 503 proved
  live (postgres stopped → back), the user's own PDF driven end to end through the real API, and a
  **real failed job** produced so the trace could be read the way an operator reads it.

**What passes (re-run by the manager, the real numbers):**

| box | result |
|---|---|
| the worker runs the fixed code | `p2 True True` ✓ (and the worker's image was on `<none>` before) |
| the drift check exists and passes | three `MATCH` lines and *"no drift: every service runs the repository's code."*, **exit 0** ✓ — and the **ai and the worker carry the same hash** (`11bc8c31…`), so the pair check is real |
| **the drift check fails when the code moves** | a probe file in `apps/ai/app` → **exit 1**, naming both services and both hashes (*"the running container is NOT the repository's code"*) → the file removed → **exit 0** again ✓. **A check that cannot fail is worth nothing; this one can.** |
| the start-up path cannot leave a stale container | `./scripts/dev.ps1` → **exit 0** in 133 s: build → TCP wait → api 0002 → ai 0006 → the seed (350 rows) → the six services → **the drift check green inside it** ✓ |
| a database that is not ready is a 503 | proved **live** by the manager: postgres stopped → `POST /api/v1/session` → **503** `{"error":{"code":"service_unavailable","message":"The database is not ready. Try again in a moment."}}`, and the same for `POST /api/v1/documents` **with the real file** → postgres back → **201** ✓ |
| the suites | api **85 passed** · ai **314 passed, 3 skipped** · ruff clean in both · the golden gate: *"verdict: PASS"* ✓ |
| the user's own document end to end | the manager drove it through the real API: upload → job → **`done`** in **88 s**, **score 75.0, band moderate**, 4 matched / 4 missing / 6 excess, a **4 158-byte** payload ✓ (the worker's own run: 63.0 / moderate with a different JD — the score depends on the JD) |

**The box that fails: the failure line renders as one word.**

The manager made a **real** job fail (a document with no text) and read the worker's log:

```
worker-1  | 03:51:05:   0.25s → ae2757ff-…:1:run_job('ae2757ff-…')
worker-1  | analysis_failed
worker-1  | 03:51:05:   0.41s ← ae2757ff-…:1:run_job ●
```

**No job id, no step, no error class.** The brief's box says the line logs *"the error **class** and
the **step** … the message never reaches the log"* — the message is indeed absent ✓, but the class
and the step are absent too.

**Why.** `configure_logging()` — the project's JSON formatter, the one that renders the allow-listed
extras — is called in **`apps/ai/app/main.py` only** (the FastAPI app). The **worker is a separate
process** (`arq app.worker.WorkerSettings`) and never installs it, so arq's default formatter prints
`record.getMessage()` and nothing else. The extras *are* on the record — the allow-list was
extended correctly — but **nothing renders them**.

**And the test missed it, in exactly the way the 503 missed it.** The new test asserts the
**LogRecord's** attributes (`record.error_class == "ProfileExtractionError"`, `record.step ==
"extract_profile"`) — true, because the extras are set. It never asserts the **rendered line**,
which is what an operator reads. The worker's own report says it about the 503: *"the unit test
passed while the live behaviour was wrong — the live proof is what caught it."* **The same trap,
one box later.**

**The fix list:**

1. **The worker's log line must carry the facts when it is rendered.** Either install
   `configure_logging()` in the worker process (arq's `on_startup` is the natural place) or put
   the job id, the step and the class **in the message** — the message is rendered by whatever
   formatter is installed. A line an operator can grep must exist:
   `analysis_failed job=… step=extract_profile error_class=EvidenceError`.
2. **The test must assert the rendered line**, not the record's attributes — format the record the
   way the worker process formats it and assert the fields are in the string. A test that asserts
   the record cannot catch a formatter that drops the extras.
3. **A live proof**: a real failed job → the worker's log line carries the class and the step, and
   not the message.
4. **The production release has the same trap** — `scripts/release.ps1:253` still runs
   `up -d --wait` **without** `--force-recreate`, so a deployment can keep the old image exactly
   the way dev did. The worker filed it in the backlog; **my brief's file list excluded it, so it
   was out of scope by my error.** The manager widens the scope: the prod path is the one the user
   actually deploys, and it must recreate the services it rebuilds (and run the drift check) the
   way `dev.ps1` now does.

**And the manager's own error, for the record.** The manager verified T-047 and T-050 by running
the chain **inside the `ai` container** — and the runtime path is the **`worker`** container. That
is why the manager's checks said *"5 completed, 0 failed"* while the user's document kept dying:
the manager was testing the fixed code in a container that the product's own queue never used. **The
verification must run the path the product runs.** The drift check is the durable answer to that,
and it is why this task exists.

**Rework.** The unblock, the drift check, the dev script, the 503 and the failure-line *mechanism*
are accepted and must not be undone. The failure line's **rendering**, its **test**, a **live
proof**, and the **production release** are not.
