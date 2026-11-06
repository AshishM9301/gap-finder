# PLAN — gap-finder

## 1. The idea

You have a **resume** (or any document) and a **job description**. gap-finder tells you what is
missing, what to learn, which certifications apply, and how strong your fit is.

The output is a **gap report**:

- **Gaps** — the skills/experience the JD asks for that your document does not show, each one pointing
  at the exact JD line that requires it.
- **Learning plan** — per gap: the courses to take, in order, with prerequisites, hours and cost.
- **Certifications** — which certs apply and which are **formally required** vs merely preferred.
- **Score** — a match score with the factors behind it (required vs nice-to-have, years of experience,
  seniority, cert gates).
- **Fit read** — a band (`strong` / `moderate` / `weak`) with the reasoning, never a fake probability.
- **Resume tips** — what to change, aimed at the specific gaps.

The audience is a person deciding whether to apply, or what to fix before they do.

## 2. Non-goals

- Not a job board. Not an ATS. Not a recruiter tool.
- Not a CV builder or a template marketplace.
- Not a career coach with motivational content.
- Not a promise of an interview. The score is a gap score, not a hiring decision.
- Not a multi-tenant SaaS yet — no accounts, no teams, no sharing.

## 3. Users

| | |
|---|---|
| **Guest (v1)** | No login. Uploads a document + a JD, gets a report, leaves, and everything is deleted. Nothing is stored, by design. |
| **Signed-in (future)** | Email or OAuth. Gets **10 free credits** of analysis using our AI. Can also add **their own AI provider key** and spend their own budget instead. |

Only the guest path ships in v1. The schema keeps a nullable `owner_id` so adding accounts later is a
migration, not a redesign.

## 4. Feature list

### Q1 · Upload & session
- Drop a PDF / DOCX / TXT, or paste text. Cap the size, sniff the real content type, never trust the
  extension.
- Paste a job description **or** upload it as a file.
- A session is created **only** when a file is uploaded. Browsing leaves no footprint.
- **Delete on leave:** the file, the extracted text, the embeddings, the analysis and the rows are
  gone the moment the tab closes. A visible warning says so before it happens.
- A short TTL catches the case where the browser dies without saying goodbye.

### Q2 · AI pipeline
- The AI service parses the document (with an OCR fallback for scanned pages), extracts a structured
  candidate profile and a structured list of JD requirements, and stores them as artefacts.
- A **manager** (MiniMax) plans the work; a **worker** (DeepSeek) executes each brief and reports back;
  the manager verifies, accepts or sends it back with corrections.
- Every model call is logged (model, tokens, cost, latency) so spend and failures are visible.

### Q3 · Matching & score
- Skills are canonicalised against a local catalogue (aliases, synonyms) and matched exactly, by alias
  and (later) by embedding.
- The score is computed **in code** from its components. The model only explains the numbers.
- Missing skills map to courses and certifications from the catalogue.
- A self-check gate runs before anything is shown: schema, evidence, coverage, arithmetic, catalogue
  membership, freshness. A failed gate triggers one repair pass, then a visible **low-confidence**
  badge.

### Q4 · Report & polish
- The report page: score gauge + band, matched / missing / excess, tabs for Gaps, Learning plan,
  Certifications, Resume tips and Fit, and evidence popovers ("why?" → the JD quote + the document
  quote).
- Download the report (Markdown + JSON).
- An `/ops` page showing spend, latency and failures per model and per step.
- A golden-dataset test that fails CI when a prompt or model change makes the product worse.

## 5. How the score works

```
required_coverage   = matched(required skills) / total(required skills)
nice_to_have        = matched(nice-to-have skills) / total(nice-to-have skills)
experience_delta    = clamp(years_required - years_evidence, -1, +1)     # >0 = short on years
seniority_delta     = -1 (over) | 0 (par) | +1 (under)                    # >0 = under-level
cert_gate           = 1.0 if every required cert is held else 0.0   (hard gate)
experience_fit      = clamp(1 - (max(0, experience_delta) + max(0, seniority_delta)) / 2, 0, 1)

score = 100 * (0.55*required_coverage + 0.15*nice_to_have + 0.20*experience_fit + 0.10*cert_gate)
band  = strong   if score >= 75 and no required gap and cert_gate == 1
        moderate if score >= 45
        weak     otherwise
```

`experience_fit` is the **only** place the two deltas enter the score: meeting the years *and* the
level → `1.0`; one year short → `0.5`; one level under → `0.5`; both → `0.0`. Meeting or exceeding
the requirement never subtracts anything — being over-qualified is not a penalty.

Every component is stored next to the score, so the report can explain itself and the number is
reproducible. The weights live in one config file and are versioned.

## 6. Milestones

| Quest | Goal |
|---|---|
| **Q0** Foundation | Docker Compose runs postgres+pgvector, redis, api, ai and web; a fresh session can pick up work without re-researching |
| **Q1** Upload & session | a user uploads a document + JD and everything is deleted the moment they leave |
| **Q2** AI pipeline | the AI service analyses a document end to end through the manager/worker protocol, and every model call is visible |
| **Q3** Matching & score | skills match, the score is computed by code, gaps become courses + certifications, and the result passes the self-check gate |
| **Q4** Report & polish | the report page, download, `/ops`, the golden-eval CI gate and a production compose overlay |

## 7. Success criteria for the MVP

1. A user uploads a resume and a JD and gets a report in under a minute on a normal laptop.
2. Every gap in the report points at the JD line that demands it — no unsourced claims.
3. The score is identical when the same input is analysed five times.
4. Every missing skill has at least one concrete course, and certifications say whether they are
   required or preferred.
5. When the user leaves, the file and the analysis are gone — and a test proves it.
6. The whole thing runs from `docker compose up` on a laptop, and moves to a server by changing the
   compose overlay and the env.

## 8. The privacy promise

> **Nothing is stored. The session exists only while you are here.**

- A session is created only when a file is uploaded.
- Closing the tab deletes the file, the extracted text, the chunks, the embeddings, the analysis and
  the rows. A TTL sweep catches the case where the browser dies without warning.
- Identifiers are redacted **before** any provider sees the text.
- Nothing user-derived is ever committed to git, written into a task report, or pasted into a log.
- We keep one PII-free audit line per session: a hash, counts, tokens, cost and duration.

## 9. Future (parked — questions to ask when we get there)

- Accounts: email/password, Google, GitHub or a magic link?
- Credits: what is one credit? Do the 10 free credits reset monthly or are they one-off?
- Bring-your-own-key: which providers may a user add, and where are their keys stored?
- "Which AI we used": do we show the model name, the provider, or both?
- What happens at zero credits?
