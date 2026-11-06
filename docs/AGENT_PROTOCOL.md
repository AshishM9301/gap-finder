# AGENT PROTOCOL

How the **manager** and the **worker** interact — in the app (runtime) and on the build (dev
workflow). Same vocabulary, same lifecycle, two implementations.

---

## 1. The two worlds at a glance

| | **Dev workflow** — how we build gap-finder | **Runtime** — how the app analyses a document |
|---|---|---|
| Who | **Manager** = a MiniMax session. **Worker** = a DeepSeek session. Separate sessions, never shared. | **Manager agent** = MiniMax inside `apps/ai`. **Worker agent** = DeepSeek inside `apps/ai`. |
| Where the work lives | Markdown files in `docs/tasks/` | Rows in `tasks`, `task_reports`, `task_verifications`, `decisions` |
| The ledger | **git history** | `job_events` |
| The board | `docs/tasks/README.md` | `jobs` + `job_events`, streamed to the browser over SSE |
| A unit of work | `docs/tasks/T-0xx-<slug>.md` | a `tasks` row + its brief |
| The worker's output | `## Report` section appended to the task file | a `task_reports` row |
| The manager's verdict | `## Manager review` section | a `task_verifications` row |
| Failure | `## Blocker` + the escalation loop (`AGENTS.md` §12) | a `task_reports` row with `status=failed` + a `diagnosis`, and the manager creates the next task |
| Readability | the files | `run.md` + `report.md` written per job |

**Why the runtime uses rows and not markdown files:** the runtime has to delete everything the moment
the user leaves, and a `DELETE … WHERE session_id = ?` is transactional and testable while a directory
sweep is neither. The runtime also has no handoff problem — the manager and worker live in one job —
so the file protocol would cost more than it buys. The dev workflow has exactly the opposite
properties: it spans days, spans sessions, and needs a readable, git-backed trail. Hence markdown
there, rows here.

---

## 2. Roles

| | **Manager** | **Worker** |
|---|---|---|
| Owns | The plan, the task list, the decisions, the final narrative | One task at a time |
| Reads | Task states, worker reports, artefacts, the catalogue | **Only its own brief** + the artefacts the brief names |
| Writes | Task briefs, verifications, decisions, the narrative | Artefacts, its own report |
| Never | Executes domain tools (no search, no parsing) | Creates or amends a task · marks anything verified · touches another task's artefacts |
| Model | `MiniMax-M3.1-Flash` (`MiniMax-M3` for cheap turns) | `deepseek-v4-pro` (hard steps) / `deepseek-flash` (bulk steps) |

The split is deliberate: the manager never wades through raw document text (it reasons over
summaries and structured objects), and the worker never makes product decisions (it executes a
spec). When a report is wrong you can inspect the manager's plan and the worker's artefacts
separately.

---

## 3. The task lifecycle (both worlds)

```
                    ┌──────────── amend / revise ────────────┐
                    │                                        │
  ready ──claim──► in-progress ──report(done)──► review ─────┤
                    │                              │           │
                    │                              ▼           ▼
                    └──report(failed)──► blocked ──► verified  (new task, new attempt)
                                          │
                     ┌──────────┬─────────┼──────────┬───────────┐
                     ▼          ▼         ▼          ▼           ▼
                   retry    reassign     split     escalate      skip
```

| Status | Meaning | Who sets it |
|---|---|---|
| `ready` | Can be claimed | Manager |
| `in-progress` | A worker owns it | Worker (claims) |
| `review` | The worker finished; **the manager must verify** | Worker |
| `done` | The worker finished and the report exists | Worker (dev: `review` → `done` after verification) |
| `verified` | The acceptance criteria were confirmed | Manager / gate |
| `blocked` | It failed; a diagnosis is attached | Worker |
| `escalated` | It cannot proceed automatically | Manager |

> In the **dev workflow** the vocabulary is `ready · in-progress · review · done · blocked`
> (`AGENTS.md` §7). In the **runtime** it is `ready · in-progress · review · done · blocked ·
> escalated`. Same words, one extra for "a human must look at this".

**`done` is not `verified`.** A task is *done* when the worker says so; it becomes *verified* only
after the deterministic checks pass and the manager accepts it.

---

## 4. The brief (manager → worker)

The brief is the whole contract. The worker gets no project context and needs none.

```
id            : t03
title         : Extract the candidate profile
objective     : Read artifacts/parsed-text.json and produce the candidate profile.
inputs        : [{artifact: "parsed-text.json", sha256: "…"}]
output        : {path: "extracted-profile.json", schema: "extracted-profile.schema.json"}
acceptance    :
  - Every skill mentioned anywhere in the document appears in the profile
  - Every profile field cites its source span (artifact + line range)
  - The output validates against the schema
allowed_tools : [read_artifact, write_artifact, extract_profile]
budget        : {max_tool_calls: 6, max_model_calls: 3, timeout_seconds: 120}
role          : worker
```

Rules:
- `acceptance` is **never empty**. A task without acceptance criteria cannot be verified, so it is
  not ready to start.
- `allowed_tools` is enforced by the tool layer, not by a prompt line.
- `inputs` are named by artefact + hash, so the worker cannot silently read something else.
- The budget is a hard ceiling: exceeding it produces a `blocked` task, not a runaway bill.

---

## 5. The report (worker → manager)

```
status       : done | failed
summary      : …
findings     : [ … ]
claims       : [{text: "…", evidence: [{artifact: "…", span: "…"}]}]
artifacts    : [{kind: "extracted-profile", path: "…", sha256: "…"}]
self_check   : [{criterion: "…", pass: true, evidence: "…"}]
error        : {class, message, at_step, retryable}          # when failed
diagnosis    : {root_cause, evidence, suggested_fix, suggested_next_action}
```

- Every claim cites evidence. A claim without evidence is a defect.
- `self_check` is **self-reported and not trusted** — the manager re-verifies.
- On failure the worker writes the `diagnosis` block. That diagnosis is **input**, not truth.

---

## 6. The verification (manager → ledger)

The manager reads the report and the artefacts, then runs the **deterministic gate**:

| Check | Fails when |
|---|---|
| schema | the artefact does not validate against its schema |
| evidence | a gap cites a JD span that does not contain the requirement |
| coverage | a required skill is missing from matched ∪ missing ∪ excess, or appears twice |
| arithmetic | the reported score ≠ the score recomputed from its own components |
| catalogue | a course or certification is neither in the catalogue nor carries a source URL |
| freshness | a certification's status is undated or stale |

Then the **LLM critic** (a rubric + a structured verdict, on a cheap model, different from the
generator). Then **one** repair pass. If it still fails, the report ships with
`low_confidence: true` and the list of failed checks.

The manager's decision vocabulary:

| Decision | Effect |
|---|---|
| `accept` | the task is verified; the manager creates the next task |
| `revise` | a new attempt on the same task with an amended brief (cites what was wrong) |
| `reassign` | a new task, different approach / tools / model |
| `retry` | the same brief, a fresh attempt (transient failure) |
| `split` | the task is replaced by smaller tasks |
| `escalate` | stop; ship with low confidence, or ask a human |
| `skip` | drop the task with a recorded reason |

Every decision is stored with its rationale, so the reasoning of a whole run is reconstructable.

---

## 7. Progress, live, in the browser

`job_events` is the runtime's ledger. Each row is appended, never updated:

```
seq  step                  status    message
1    parse_document        started   Reading the document
2    parse_document        ok        Parsed 2 pages, 18 KB of text
3    extract_profile       started   Extracting the candidate profile
4    extract_profile       ok        Profile extracted, 14 skills
…
19   gate                  ok        All 6 checks passed
20   report                ok        Report ready
```

The API relays these rows to the browser over SSE (`docs/API.md` §3). The progress bar is this table
— nothing else. The manager's `TodoListMiddleware` plan is rendered as the step list, so the user
sees the manager's actual plan, not a fake progress bar.

---

## 8. Artefacts

| Kind | Produced by | Used by |
|---|---|---|
| `parsed-text` | the parser | the extraction chains |
| `extracted-profile` | the worker | the matcher |
| `extracted-requirements` | the worker | the matcher |
| `canonical-skills` | code | the matcher |
| `match-table` | code | the scorer, the report |
| `score-report` | code | the narrative, the gate |
| `research-notes` | the worker (agent) | the learning plan |
| `learning-plan` | the worker | the report |
| `narrative` | the manager | the report |
| `diagnosis` | the worker | the manager's next decision |

Artefacts are files under `data/artifacts/{job_id}/`, referenced from `task_reports.artifacts` with
their sha256. They are written once; a corrected artefact is a new file with a new hash.

---

## 9. Failure handling

| Failure | Detection | Recovery |
|---|---|---|
| The worker crashes mid-task | the task stays `in-progress`; its lease expires | the job's sweeper returns it to `ready` with `attempt + 1` |
| The worker's output is wrong | the gate fails | the manager `revise`s with the failing check named |
| The manager crashes before deciding | a `review` task with no verification row | on restart the manager sees the undecided task and decides |
| A provider is down | `ModelFallback` → the cheap model; otherwise the call fails | the task goes `blocked` with a diagnosis; the job retries once |
| The budget is exhausted | `ModelCallLimit` / `ToolCallLimit` | the task goes `blocked`; the job ends with `low_confidence` |
| An artefact file is lost | the sha256 in `task_reports` no longer matches | the manager re-runs the producing task; the loss is visible |
| The whole job dies | `jobs.status = failed` + `job_events` | the API reports the failure; the session data is still deleted on leave |

Nothing is hand-waved: a failure always produces a `diagnosis`, and the dev workflow's equivalent is
the escalation loop in `AGENTS.md` §12.

---

## 10. The rules that make this safe

1. **The LLM never computes the score.** Code computes it; the model explains it.
2. **A claim without evidence fails the gate.** No unsourced gaps reach the user.
3. **The worker's self-check is not trusted.** The manager re-verifies.
4. **One repair pass, then ship with low confidence.** No infinite judge loops.
5. **Budgets are enforced by middleware, not by prompts.**
6. **The worker cannot see the project.** Its brief is the contract.
7. **Artefacts are written once and hashed.**
8. **Events are appended, never edited.**
9. **The report shows what was computed.** The model cannot change a number.
