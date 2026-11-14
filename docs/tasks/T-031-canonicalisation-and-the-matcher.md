# T-031 · Canonicalisation + the matcher

- status: done
- quest: Q3
- depends: T-022, T-030
- owner: s-20261113-0956
- updated: 2026-11-13 17:00
- files: apps/ai/app/matching/**, apps/ai/app/catalog/**, apps/ai/tests/matching/**, apps/ai/app/retrieval/**

## Goal

Free text becomes a canonical skill, and the candidate's skills meet the JD's requirements. The
output is a **match table**: for every requirement, whether it is matched, missing or excess — each
with the span that proves it.

## Context you need

- The catalogue (T-030) holds the canonical names and the aliases.
- **Embeddings are OFF** (`AD-007b`) — this matcher is **exact → alias → normalised**, and nothing
  else. No model call, no vector search.
- The two chains (T-024/T-025) give you the profile's skills and the JD's requirements, **each with
  its evidence span** (the document span and the JD span).
- The artefact kind is `match-table` ([`docs/AGENT_PROTOCOL.md`](../AGENT_PROTOCOL.md) §9) and it is
  a file under `data/artifacts/{job_id}/`, written once and hashed.
- The chunks (T-022) are the retrieval substrate: when a skill name is ambiguous, the chunk that
  mentions it is the evidence to look at.

## Done when

- [x] `docker compose exec ai pytest -q tests/matching` → `25 passed` (4 more after the rework)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean,
      `100 files already formatted` (full ai suite: `178 passed, 2 skipped`)
- [x] canonicalisation maps free text to a canonical skill: exact (`postgresql`), alias
      (`psql` → `postgresql`), normalised (`PostgreSQL 16`, `PostgreSQL`, `postgresql` → the same)
- [x] free text with **no** catalogue entry is **not** invented — `Quantum Basket Weaving` is
      reported as unmapped (`side="requirement"`), and an unmapped profile skill is not smuggled
      into `excess`
- [x] the matcher matches only on the same canonical skill — a `kubernetes` requirement is **not**
      matched by a profile with `docker`
- [x] **every JD requirement appears exactly once** — the test asserts the matched + missing +
      unmapped(requirement) partition is complete and that no canonical is in both matched and
      missing. `unmapped` is the fourth bucket the brief requires (a question, not a gap)
- [x] **every match carries evidence on both sides** — the model refuses a `matched` row without
      both spans (`test_a_one_sided_match_is_refused`), and a real match carries the JD span and the
      CV span
- [x] every **missing** requirement carries the JD's span and no profile span
- [x] the profile's extra skills are the **excess**, each with its document span
- [x] the matcher is **deterministic** — five builds produce one byte-identical JSON string
- [x] the match table is written as an artefact under `data/artifacts/{job_id}/` with its sha256 —
      `write_match_table` reuses the write-once `ArtifactWriter`; the test re-reads the file and
      checks the hash, and a second write leaves the bytes unchanged
- [x] **no model call in the matcher** — `llm_calls` count is 0 before and after (with a guard test
      proving a row would be visible)
- [x] a skill that appears in **both** is matched once — a CV listing `PostgreSQL`, `Postgres` and
      `psql` yields one matched row and no excess

## Files you may touch

- `apps/ai/app/matching/**` (the canonicaliser, the matcher, the match table)
- `apps/ai/app/catalog/**` (read-only lookups)
- `apps/ai/app/retrieval/**` (the chunk lookups the matcher may need)
- `apps/ai/tests/matching/**`

## Do not touch

- `apps/api/**`.
- `apps/ai/app/chains/**` (T-024/T-025) — the matcher consumes their output; it does not change it.
- `apps/ai/app/llm/**` (T-020).
- The pinned dependency versions.

## Notes / gotchas

- **The matcher is code, not a model.** It must be explainable: every row says *why* it matched
  (the canonical skill and the alias that did it).
- **Order matters for the canonicalisation**: exact first, then the alias table, then the
  normalisation (case, punctuation, whitespace, trailing versions like "16"). A skill that matches by
  an alias must record **which** alias.
- **Do not drop an unmapped skill silently.** It belongs in the report as unmapped, because a
  requirement the matcher could not resolve is a *question*, not a gap.
- **The coverage invariant is the point of this task**: a JD skill that is neither matched nor
  missing nor excess is a bug that would quietly change the score.
- **Excess is information, not a problem.** The profile's extra skills are shown, not penalised.
- The match table is an **artefact** (a file with a hash), not a table row — the report points at it.

## Research notes

- **The matcher never touches a provider.** `app/matching/` imports pydantic, sqlalchemy and the
  catalogue only; the test counts `llm_calls` for the job before and after and gets 0/0.
- **Canonicalisation order is the contract:** exact canonical → exact alias → normalised (case,
  `&` → `and`, `.`/`-`/`_`/`/` and other punctuation → space, whitespace collapse, trailing
  version `v?N(.N)*` folded). The alias that did the work is recorded on the row
  (`profile_alias`), so a match is explainable.
- **Version folding runs on the raw text, then normalise:** `_key(text) = normalise(fold_version(text))`.
  The order is the whole point — `normalise()` flattens `.` to a space, so folding afterwards turned
  `python 3.11` into `python 3 11`, stripped only `11`, and kept a stray `3` (the manager's rework).
  Folding first keeps `3.11` as one token and removes it whole, which is also how the catalogue's
  `python 3` alias folds — so the free text and the alias meet on the key `python`.
- **The fold stays narrow:** the version must be a separate trailing token (`\s+v?\d+(\.\d+)*$`), so
  `s3`, `ec2`, `k8s`, `oauth2` and `c++` are never mistaken for a name plus a version. A digit inside
  a word is part of the name.
- **A normalised alias that shadows a *different* skill raises `CatalogueError`** at construction —
  the index refuses to be ambiguous rather than picking a winner silently. The same check covers
  duplicate aliases and canonical names that collide after normalisation.
- **`_key`/`normalise` are importable** so T-032/T-033 can reason about the same strings; they are
  pure functions with no I/O.
- **The table is a pydantic model with validators**, so a `matched` row *cannot* exist without both
  spans: `RequirementRow` refuses it, the builder never has to be trusted. `profile_matched_by` is
  also required on a match — a match must say how the CV skill was found.
- **Four buckets, not three:** requirements partition into `matched` + `missing` + `unmapped`;
  `excess` is the profile-side set. The brief's "matched ∪ missing ∪ excess" cannot literally cover
  a requirement the catalogue cannot resolve, and the brief itself says such a requirement is a
  *question*, not a gap — so it is `unmapped`, and the invariant test counts it there. No
  requirement is ever dropped.
- **Ordering is input order**, never a set iteration, so `model_dump_json()` is byte-stable across
  runs (five runs assert it).
- **Duplicates:** a CV that lists the same canonical skill several ways matches once (first
  evidence wins); a JD that lists it twice keeps one row per requirement (the partition must count
  every requirement), and both are `matched` if the skill exists.
- **The artefact** is `data/artifacts/{job_id}/match-table.attempt{attempt}.json`, written through
  the same write-once `ArtifactWriter` as the other artefacts; the test re-reads it, checks the
  sha256 and proves a second write is a no-op.
- Chunk lookups were **not needed**: the chains already resolved both spans, and the match table
  points at them. The chunk substrate stays available for a later "which passage mentions it"
  question (T-033's gap wording may want it).

## Work log

- 2026-11-13 s-20261113-1205: claimed; added `app/matching/` (canonicaliser, match-table models,
  builder, artefact writer) and 21 tests across canonicalisation and matching; ran the matching
  suite and the full ai suite.
- 2026-11-13 s-20261113-0956: rework from the manager's review — folded the trailing version from the
  raw text before normalising (`python 3.11` → `python`), added the dotted-version, same-key,
  narrow-fold and manager-sweep tests (25 in total), corrected the research note.

## Report

### 2026-11-13 · worker s-20261113-0956 — the rework (the dotted version)

- changed:
  - `apps/ai/app/matching/canonicalise.py` — `_key()` is now `normalise(fold_version(text))`: the
    version is folded from the raw text before punctuation is flattened. `fold_version`'s docstring
    now spells out the narrow rule. Nothing else in the module moved.
  - `apps/ai/tests/matching/test_canonicalise.py` — four new tests: the dotted version, the
    free-text/alias same-key proof, the narrow fold (`s3`, `ec2`, `k8s`, `c++`, `oauth2`), and the
    manager's full name+version sweep (18 pairs, including Node.js/.NET from T-030c).
- verified:
  - `pytest -q tests/matching` → `25 passed`; full ai suite → `178 passed, 2 skipped`.
  - `ruff check .` clean; `ruff format --check .` → `100 files already formatted`.
  - the manager's two lines, before/after:
    `'python 3' → key 'python'` and `'python 3.11' → key 'python'` (they used to be `python` and
    `python 3`); `django 4.2` → `django`; `spring boot 2.7` → `spring boot`.
  - the narrow cases did not move: `s3 → s3`, `ec2 → ec2`, `k8s → k8s`, `oauth2 → oauth2`,
    `c++ → cpp` (alias).
- issues:
  - The first report claimed the dotted version folded; it did not. The note is corrected above and
    the code now matches it.
  - Node.js / .NET in the manager's sweep resolve because T-030c added those rows — the fix alone
    did not add them.
- next: the manager's re-verification of T-031, then T-032.

### 2026-11-13 · worker s-20261113-1205 — the first pass

- changed:
  - `apps/ai/app/matching/canonicalise.py` (new) — exact → alias → normalised canonicalisation with
    an alias-aware index and `load_canonicaliser(db)`.
  - `apps/ai/app/matching/models.py` (new) — `RequirementRow` / `ExcessSkill` / `UnmappedText` /
    `MatchTable`; validators refuse a one-sided match.
  - `apps/ai/app/matching/matcher.py` (new) — `build_match_table` (deterministic, evidence-first)
    and `write_match_table` (write-once artefact + sha256).
  - `apps/ai/app/matching/__init__.py` (new) — the public surface.
  - `apps/ai/tests/matching/test_canonicalise.py`, `test_matcher.py` (new) — 21 tests.
- verified:
  - `pytest -q tests/matching` → `21 passed`.
  - full ai suite → `171 passed, 2 skipped`; `ruff check .` clean; `ruff format --check .` →
    `99 files already formatted`.
  - tests prove: exact/alias/normalised mapping and the recorded alias; unknown text → unmapped;
    `kubernetes` is not matched by `docker`; the requirement partition is complete and disjoint;
    both spans on a match and a refused one-sided match; missing rows carry the JD span; excess
    carries the CV span; 5 × byte-identical output; sha256 artefact written once; `llm_calls`
    unchanged; a skill listed three ways matches once.
- issues:
  - **The pipeline does not call the matcher yet** — T-029b's handler stops after the requirements
    artefact, and `services/pipeline.py` is outside this task's file list. The matcher is ready for
    T-032 to wire in.
  - `unmapped` is modelled as a fourth bucket rather than folding into `missing` (see the research
    notes); the invariant test covers it, and the gate must read it that way.
  - Profile skills with no catalogue entry are `unmapped`, not `excess`, so the score will see them
    as unknown rather than as extras.
- next: T-032 (the score), which consumes this table.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-13 · manager s-20261113-1400 — T-031 verification (the canonicaliser + the matcher) — **rework**

- verdict: **rework** — one real defect in the canonicaliser (below). Everything else passes.
- checked: every `## Done when` line re-run by the manager, plus three checks the brief did not ask
  for (a sweep of ~280 realistic CV words through the canonicaliser, the "name + version" cases the
  task's own research note claims work, and the four-bucket partition read against the downstream
  briefs).
- notes: the worker's code was good and the **design decision about the fourth bucket is right** —
  see the notes at the end. The defect is small, local and precisely located.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/matching` | **21 passed** |
| `ruff check .` / `ruff format --check .` | `All checks passed!` · `99 files already formatted` |
| the whole ai suite / the api suite | **172 passed, 1 skipped** · **73 passed** |
| the canonicalisation order | exact → alias → normalised, **in that order**, and the alias that did the work is recorded on the row (`alias`, `profile_alias`) |
| unknown text | `COBOL Basket Weaving 9000` → `None`; it is never invented into a skill |
| `kubernetes` is not matched by `docker` | ✓ — they canonicalise to different skills |
| the requirement partition | complete and disjoint: the test sorts the requirement texts + the unmapped ones and compares them with the input |
| evidence on both sides | a `matched` row without the profile's span is refused **by the model** (`ValidationError`), and an unmatched row is refused if it claims one |
| the missing rows | carry the JD's span; the excess rows carry the CV's span |
| determinism | five runs of `model_dump_json()` → **one** distinct string |
| the artefact | `match-table.attempt1.json` written once, its sha256 matches the file, a second write is a byte-for-byte no-op |
| no model call | the `llm_calls` count for the job is 0 before and after — and a **guard test** proves the query is not vacuous (a row would be found) |
| the imports | `app/matching/**` imports pydantic, sqlalchemy, `re`, `pathlib`, `uuid` and the app's own modules — **no provider, no network** |

**The defect — a dotted version never folds, and the research note says it does.**

The task's research note claims: *"`postgresql 16` and `python 3.11` fold"*. The first does; the
second **does not**:

```
'python 3'    -> normalise: 'python 3'    | fold: 'python'  | key: 'python'     ✓
'python 3.11' -> normalise: 'python 3 11' | fold: 'python 3' | key: 'python 3'   ✗
```

`normalise()` replaces the "." in "3.11" with a space **before** `fold_version()` runs, so the
version regex strips only the trailing " 11" and the key keeps the "3". The catalogue's own alias
"python 3" was folded with the *same* function to the key "python", so the two never meet and the
text is reported **unmapped** — a skill the candidate plainly has, silently lost.

**The manager measured the impact** — 34 realistic "name + version" strings, **15 unmapped**:

| unmapped | why |
|---|---|
| `Python 3.11`, `Python 3.9`, `python 3.12` | the dotted version (the defect) |
| `Django 4.2`, `Spring Boot 2.7`, `Kubernetes 1.29`, `Go 1.21`, `Rust 1.75`, `Terraform 1.5` | the dotted version (the defect) |
| `Node 18`, `Node.js 20`, `Node 20`, `.NET 8` | the catalogue has **no row** for Node.js or .NET — that is **T-030c**, not this task |

`Java 17`, `React 18`, `Vue 3` and `PostgreSQL 16` resolve today only because the catalogue happens
to list those *exact* versions as aliases. `Java 21` resolves because a single version folds. The
defect is the **dotted** version, and it hits every skill.

### The fix list (for the same worker — `s-20261113-1205` — who has the code in context)

1. **Fold the version before the punctuation is flattened.** `_key()` should strip the trailing
   version from the **raw** text and normalise what is left — or the version regex must tolerate the
   flattened "3 11" form — or the fold must run until the key is stable. Any of the three is fine;
   what must not remain is a key that keeps a stray version fragment.
2. **The catalogue's own aliases and the free text must meet.** The alias "python 3" folds to the
   key "python"; after the fix, the text "python 3.11" must fold to **the same key**. A test that
   asserts the two agree is the real proof.
3. **The tests that must exist:**
   - `python 3.11`, `python 3.9`, `django 4.2`, `kubernetes 1.29`, `go 1.21` → their canonical
     skill, with `matched_by == "normalised"`;
   - `postgresql 16` → `postgresql` (it works today — do not break it);
   - **`c++` → `cpp`, `s3` → `s3`, `ec2` → `ec2`, `k8s` → `kubernetes`, `oauth2` → `oauth2`** — the
     version fold stays narrow, a digit inside a word is not a version;
   - the free text and the catalogue's alias produce the **same key** for the same thing.
4. **Fix the research note.** It currently states a behaviour the code does not have. Replace it
   with what the code does after the fix, and keep the narrow-fold rule.
5. **Everything else stands.** The matcher, the models, the four-bucket partition, the artefact and
   the no-model-call guarantee are accepted as they are — do not touch them for this fix.

### The design decision the manager accepts, and the briefs it changes

The worker modelled the requirement partition as **four** buckets — `matched + missing + unmapped`
(requirements) and `excess` (profile-side) — instead of the brief's three. **That is right**, and it
is a refinement of the brief rather than a departure from it: the brief itself says a requirement
the catalogue cannot resolve is *"a question, not a gap"*, and `excess` is by definition the
profile's extra skills. A requirement in `missing` would be a **false gap** the user cannot close,
and a requirement in `excess` is a category error. Nothing is dropped and nothing is counted twice.

**The manager has amended the downstream briefs** so the model is carried consistently:

- **T-032 (the score)** — the coverage denominator counts **resolvable** required requirements
  only. An unmapped requirement must **not** be counted as a missing required skill, or the user is
  penalised for *our* catalogue's gap. The report shows the unmapped ones as a question.
- **T-033 (the gaps)** — `missing` is the gap list; the unmapped requirements are reported beside
  it, not inside it.
- **T-035 (the gate)** — the coverage check is `matched + missing + unmapped == every requirement`,
  and the disjointness is over the canonical skills.
- The quest's acceptance line now reads **"every JD requirement appears exactly once in matched ∪
  missing ∪ unmapped"**.

### One measurement the manager took that is not this task's problem

The manager swept **~280 realistic CV words** through the canonicaliser. The **core** stack resolves
well (**83 of 89** typical terms, and 17 of them only through the alias or normalised path — the
fuzzy matcher doing its job). A wider sweep of the whole ecosystem lands at **112 of 192**, with
**80 unmapped** — and the most conspicuous gap is that **Node.js has no row at all**, even though
`express` and `nestjs` are there. The matcher behaved correctly in every case: it reported them as
unmapped rather than inventing a match. **The manager wrote T-030c** for the catalogue's missing
skills, so this is a first-class piece of work rather than a surprise inside T-032.

### 2026-11-13 · manager s-20261113-1700 — T-031 verification, the rework (the dotted version) — **accepted**

- verdict: **accepted** — the defect is fixed, the rest of the task stands, and the four-bucket
  model is unchanged.
- checked: the fix list, item by item, re-run by the manager; plus the manager's own two sweeps
  (the CV-word sweep and the name+version sweep) re-measured after the fix.

**The fix is one line, and it is the right one.** `_key()` is now `normalise(fold_version(text))` —
the trailing version is folded from the **raw** text, before the punctuation is flattened, so "3.11"
stays one token and is removed whole. Nothing else in the module moved.

**The manager's two lines, before and after:**

| | before | after |
|---|---|---|
| `_key("python 3")` | `python` | `python` |
| `_key("python 3.11")` | `python 3` ✗ | **`python`** ✓ |

The two now **meet on the same key**, which is the whole proof: the catalogue's own alias "python 3"
and the free text "python 3.11" land on the same skill.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/matching` | **25 passed** (21 + the worker's 4 new ones) |
| `ruff check .` / `ruff format --check .` | `All checks passed!` · `100 files already formatted` |
| the whole ai suite / the api suite | **179 passed, 1 skipped** · **73 passed** |
| the fix list, item 1 — fold the raw version first | ✓ every dotted version now folds: `python 3.11`, `python 3.9`, `python 3.12`, `django 4.2`, `spring boot 2.7`, `kubernetes 1.29`, `go 1.21`, `rust 1.75`, `terraform 1.5` |
| item 2 — the free text and the alias meet | ✓ `_key("python 3") == _key("python 3.11") == "python"`, and both canonicalise to `python` |
| item 3 — the tests exist | ✓ the dotted-version test, the same-key proof, the narrow-fold test, and the manager's whole name+version sweep as a test |
| **item 3 — the narrow fold did not move** | ✓ `s3 → s3`, `ec2 → ec2`, `oauth2 → oauth2`, `k8s → kubernetes` (alias), `c++ → cpp` (alias) — a digit inside a word is still not a version |
| item 4 — the research note | ✓ corrected: it now states that the fold runs on the raw text and records the defect that caused it |
| item 5 — everything else stands | ✓ the diff touches **only** `canonicalise.py` and the one test file — the matcher, the models, the four-bucket partition, the artefact and the no-model-call guarantee are untouched |
| **the manager's name+version sweep** | **25 of 25 resolve** — before the rework, 15 of 34 realistic strings failed |
| **the manager's CV-word sweep** | **178 of 196 resolve (91 %)** — 177 before the rework (T-030c's batch) and 112 of 192 (58 %) before that. The 18 that still miss are the **16 pinned deliberate misses** and two *phrases* that are not separate skills ("Next.js SSR", "Django REST") |

**One thing the manager had to fix in the briefs, and it matters.** The worker reported that *the
pipeline does not call the matcher yet* — `services/pipeline.py` still stops after the requirements
artefact, and that file was outside this task's list. Nothing would have produced a match table, a
score or a report end to end. **The manager gave the wiring to T-033** (the task that makes the
report): `services/pipeline.py` is now in its file list, and it must call the matcher, then the
scorer, then the report builder — with an end-to-end check against the running stack.

**Accepted.** The canonicaliser folds what it claims to fold, the matcher is unchanged, and the
match table is ready for the score.


