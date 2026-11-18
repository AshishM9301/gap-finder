# gap-finder

Upload a **PDF/DOCX/TXT** and a **job description** → get back what is missing, what to learn,
which certifications apply, and how strong the fit is.

> **Nothing is stored.** The session and your file are deleted the moment you leave.

---

## Contents

1. [What's being built now](#whats-being-built-now--q6--exact--fast) — the work in progress
2. [What you get](#what-you-get)
3. [User manual](#user-manual) — how to use it, and how to read the report
4. [How the AI works](#how-the-ai-works) — the chain, the whole flow, and what the model is allowed to do
5. [What happens in the backend](#what-happens-in-the-backend) — three services, one queue, one database
6. [The stack](#the-stack)
7. [Local start](#local-start)
8. [Read this first](#read-this-first)
9. [Rules that are not negotiable](#rules-that-are-not-negotiable)

---

## What's being built now · Q6 · Exact & fast

> **In progress** — on the branch `feature/q6-exact-and-fast`, off `main`. **Nothing is committed
> yet**; the quest and the briefs are for review.
> The quest: [`docs/quests/Q6-exact-and-fast.md`](docs/quests/Q6-exact-and-fast.md) ·
> the briefs: [`docs/tasks/`](docs/tasks/) · the board: [`docs/tasks/README.md`](docs/tasks/README.md)

**The problem.** An analysis takes **~5 minutes**, and the time is not spent where you would guess.

**Three findings:**

1. **The clock is decode, not work.** The document is ~3 000 tokens — about **1 % of a reasoning
   call**. Splitting it, chunking it or embedding it moves nothing; **the number of reasoning calls
   is the clock**, and there are three or four of them, back to back.
2. **The model is copying text, and the product is built to catch the copies.** The extraction asks
   the model to quote the document *"character for character"*. That is why the repo carries a
   four-pass quote locator, an exclusion policy, a repair pass and a `warnings` channel — **all of it
   exists to catch the model's copying mistakes.** A model that *names* the claim and code that
   *finds* the span cannot make the mistake, and the evidence is exact by construction.
3. **Two silent false gaps live today.** The input is truncated at 12 000 characters, so the tail of a
   long CV is never extracted and its skills read as gaps. And the catalogue resolves ~90 % of the
   terms real CVs use — today the model's understanding absorbs the missing 10 %, and without it they
   become **false gaps**: the user is told to learn skills they already have.

**What changes**

| | Today | After |
|---|---|---|
| Finding the skills | a model reads 12 000 characters and copies quotes | a **deterministic scan** — the catalogue's 350 skills and 757 aliases — with **exact spans** |
| The evidence | the model's quote → the locator → possibly excluded | **the span is the evidence** — it cannot be mis-copied |
| Negation ("I have *never* used X") | the model handles it | the model still handles it — but only the **ambiguous spans** are sent to it |
| The JD's requirements | a model reads the whole JD and copies quotes | one call for the **requirement list and the flags**, and **code** finds the spans |
| The narrative | a model call | a deterministic fallback first, the polished version after |
| **Model calls** | **3–4** | **1** |
| **Time** | **~5:00** | **~26 s** (≈60 s with the polished narrative) |

**What does not change:** the score, its six factors, its three bands, the matcher, the certificate
gate, the six self-checks, and the report's shape. The score stays in code (`AD-006`) — the model
explains the numbers, it never computes them.

**The rule this work obeys:**

> **Discovery needs completeness; retrieval optimises for relevance. Never let a retriever decide what
> a gap is.**

A gap-finder's "gaps" are *defined* by what was **not** found, so anything a retriever fails to
surface becomes a false gap — with no warning. Retrieval therefore has exactly one job here: propose
candidates for the "outside our catalogue" bucket, and let the scan verify them. It needs an
embedding provider that does not exist yet, so it stays parked
([`docs/research/06-the-splitter-and-rag-recall.md`](docs/research/06-the-splitter-and-rag-recall.md)).

**The order.** The first task is a **gate**, not a feature: measure the real per-step latency out of
the ledger and the catalogue's real coverage on real CVs. **Nothing in the pipeline changes until
those numbers are in.** Then the accuracy work (the truncation, the section labels, the scan), the
model call, and the re-recorded golden dataset — the current gate replays recorded output, so it is
blind to all of this until it is re-recorded.

**Two limits stated up front.** A term neither the catalogue nor the JD knows cannot be found by any
scan — the honest line stays: *"N skills in your resume are outside our catalogue of 350 — we can't
score them."* And a skill mentioned in passing still counts as a mention; the report says
*"appears in your resume"*, not *"you evidence Kubernetes"*.

---

## What you get

| Page | What it is |
|---|---|
| `/` | the wizard: upload a resume, paste or upload a job description, analyse |
| `/analysis/{id}` | **the report** — the match score and its band, the matched / gaps / extra split, and four tabs: **Gaps** (each one with the JD quote and the resume quote it came from), **Learning plan** (courses, order, prerequisites, hours, free or paid), **Certifications** (required vs preferred, and whether you hold them), **Resume tips & Fit** |
| | the **"New JD"** button at the top of the report: analyse the **same resume** against another job description. The file is **never uploaded twice**, and the earlier analyses stay in the session — listed with their score and band, re-openable |
| `/ops` | what the day cost: spend, latency and failures per model, from our own ledger |
| `/status` | the live health of the stack (states only — never an address) |

The report downloads as **Markdown** or **JSON**, and **"End session"** deletes everything: the
rows, the files and the folder.

Two rules shape everything you see:

- **The score is computed by code**, from a catalogue of **350 skills** (each with its aliases, its
  courses and its certifications). The model explains the numbers; it never computes them.
- **Every claim carries a quote.** A claim the model cannot cite from your document is **left out**
  of the report rather than guessed.

---

## User manual

### 1 · Upload your document

On the landing page, drop a **PDF, DOCX, TXT or MD** file into the first zone (or click it to browse).

- **Max 10 MB.** Over that you get the API's own `413` — *"Files must be at most 10 MB."* — not a
  spinner that never ends.
- The **type comes from the bytes**, never from the name. A PNG renamed `resume.pdf` is refused
  (`415`), and so is a plain ZIP renamed `resume.docx`.
- The **file name you sent is never used to build a path.** On disk it becomes
  `data/uploads/{session_id}/{uuid}.pdf`.
- The **same bytes twice** in one session return the document you already uploaded instead of a
  second copy.
- **This upload creates your session.** Browsing the site creates nothing.

### 2 · Give it the job description

Either **paste the text** (up to 20 000 characters — the field counts as you type) or **upload the JD
as a file** (same rules as your resume). Toggle between the two with the switch above the field;
both keep what you typed, so switching back and forth loses nothing.

### 3 · Analyse

Hit **Analyse**. The page then answers three questions continuously, because a silent spinner is a
lie:

| Question | What you see |
|---|---|
| *Is it alive?* | a soft pulse on the **current** row only; the finished ones go quiet |
| *What is it doing now?* | the current stage, named — *"Extracting your experience"* |
| *How far along?* | *"step 2 of 6"* beside the reported percent (the percent is not time) |

If a step takes longer than 20 seconds the hint changes to *"Still working on extract_profile —
this step takes a while."* The **skeleton of the report that is coming** is already on screen, in
the same frame, so nothing jumps when it lands.

**If it fails**, the whole trail stays on screen and the failure names the step it died in — *"It
stopped at extract_profile — Extracting your experience."* Nothing is swallowed.

### 4 · Read the report

**The header** shows the score out of 100, the band, and — importantly — **its own denominator**:

> **Scored 4 of the 7 requirements we could resolve.**

That sentence is the honest part. If the catalogue could not resolve some of the JD's requirements,
they are not counted against you.

Three tiles count what happened: **Matched**, **Gaps**, **Extra** (skills you have that the job did
not ask for — information, not a penalty).

Then the **six factors** behind the score:

| Factor | What it means |
|---|---|
| Required coverage | the share of the JD's **required** skills you match |
| Nice to have | the share of the **nice-to-have** skills you match |
| Experience fit | how your years and your level compare to the job's |
| Certificate gate | `met` only if you hold **every** required certification |
| Experience delta | `+1` = a year short · `0` = par · `-1` = over |
| Seniority delta | `+1` = a level under · `0` = par · `-1` = over |

**The band** is `Strong fit` / `Moderate fit` / `Weak fit`. `Strong` needs three things at once: a
score of 75+, **no** required gap, and the certificate gate met. A missing required certification
caps the band at `Moderate` even at 90 points. Being **over**-qualified is never a penalty.

**A `Low confidence` badge** means the self-check gate did not pass. The badge names which check
failed, and the report still ships — a flagged report beats a hidden one.

### 5 · The four tabs

**Gaps** — every requirement the JD names that your document does not show, each with:

- its **importance** and whether it is `required` or `nice to have`;
- its **courses** (link, provider, hours, free or the price) — or the honest *"No course in the
  catalogue yet — the gap is real, the help is not here."*;
- its **certifications**;
- a **"Why?"** block that expands to show the **exact JD line** the requirement came from, and the
  **exact resume line** that was matched (or `null` when nothing matched).

Underneath, **Already matched** lists what you do have, with both quotes.

**Learning plan** — one numbered step per gap, **ordered by the catalogue's prerequisite graph**
(not alphabetically), each with its prerequisites, its hour estimate (`10 h` or `no estimate`), and
its cost (`free` or `$N`).

**Certifications** — every certification **the JD names**, with `required` or `preferred`, `held` or
`missing`, the issuer, and *"Date in your CV: yes / no date in your CV"* — so you can see exactly
why a certification counts as current.

**Resume tips & Fit** — **the read** (a plain-language paragraph on how strong the fit is) and the
**resume tips**, aimed at your specific gaps.

### 6 · "What we could not place"

Under the header, the report says out loud what it could not do:

| Sentence | What it means |
|---|---|
| *"1 skill in your resume is outside our catalogue of 350 skills — we can't score it."* | your document names something the catalogue has never heard of. It is **not** a gap. |
| *"1 requirement in this job description is outside our catalogue — it is not counted as a gap."* | the JD names something we cannot place. **A question about our catalogue, not about you.** |
| *"We could not support 2 claims in your resume, so they are not in the report."* | the model cited a quote that does not support its claim. The claim was **dropped and named** rather than guessed. |
| *"Scored 4 of the 7 requirements we could resolve."* | the score's own denominator. |

Nothing the product cannot place or cannot evidence is invisible.

### 7 · "New JD" — analyse the same resume against another job

The **New JD** button sits at the **top** of the report. It opens the **same JD field** the wizard
uses, and submits it against **the same resume** — the file is **never uploaded twice**, so there is
never a second copy of your CV on disk. Your earlier analyses stay in the session, listed under the
report with their score and band; click any row to re-open that report.

### 8 · Download, or end the session

- **Download Markdown / JSON** — the file matches the page exactly.
- **"End session"** — opens a modal that names exactly what is destroyed (your files, the job
  description, every analysis, the report) and asks you to download first if you want to keep it.
  Then it is gone: the rows, the files and the folder. There is no undo.
- **Closing the tab does the same thing.** A `pagehide` beacon fires and the session is purged.
- If the browser dies without saying goodbye, a **janitor** sweeps the session within 60 seconds.

### 9 · The two diagnostic pages

- **`/status`** — the live state of `api` / `db` / `redis` / `ai`. **States only**: never a URL, a
  DSN, a hostname or a port. It answers `200` even when a dependency is down — that is the point.
- **`/ops`** — what the day cost: calls, tokens, failures, p50/p95 latency and spend **per model and
  per step**, from our own `llm_calls` table, with a drill-down into any single job. The spend shows
  as *"unknown (no price table)"* until a price table is configured — it is never faked.

### 10 · What happens to your data

<!-- diagram:data -->
```
   WHILE YOU ARE HERE                       AFTER YOU LEAVE
   ──────────────────                       ────────────────
   your file         data/uploads/{session}/     ✗  gone
   your text         data/artifacts/{job}/       ✗  gone
   the report        analyses.payload            ✗  gone
   the progress      job_events rows             ✗  gone
   the model calls   llm_calls rows              ✗  gone
   ──────────────────────────────────────────────    ──────────────────────────────────────────────
   the catalogue     skill_catalog               ✓  stays (it is ours)
   the audit row     session_audit               ✓  stays (a hash + counts)
```

| When | What |
|---|---|
| You leave (tab closed, or "End session") | the beacon fires; the rows, the files and the folder are deleted **immediately** |
| You go idle for 30 minutes | the **idle deadline** passes; the janitor sweeps it |
| 2 hours pass, whatever you are doing | the **hard ceiling** passes; the janitor sweeps it |
| The browser dies | the janitor sweeps it within 60 seconds |
| **Always** | one PII-free **audit row** survives: a hash of the session id, plus counts, tokens, cost and duration. No filename, no text, no session id in the clear. |

Your session has **two clocks**: the idle deadline (30 min) is slid by your activity, the hard
ceiling (2 h) is moved by **nothing**. While an analysis is running the sweep waits for it to
finish; an explicit "End session" never waits.

---

## How the AI works

The AI is not one big prompt. It is a **pipeline of small, checkable steps**, and the rule that
governs all of it is:

> **The LLM never computes the score. Code computes the score, its components and the band; the model
> only explains the numbers it was given.** A number that changes because the temperature changed is
> a bug.

### The chain — turning a document into structured, *evidenced* claims

Two chains do the extraction, and they are the only place a model touches your text:

- **`extract_profile`** — your document → a candidate profile: `skills`, `roles`, `years`,
  `education`, `certifications`.
- **`extract_requirements`** — the job description → a requirements set: `skills` (each with
  `required?` and `min_years?`), `certifications`, and the overall experience minimum. The
  `required` flag is read from **the JD's own wording** and is never guessed by the code.

**The anatomy of one chain** — the same shape for both:

<!-- diagram:chain -->
```
  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ your resume.pdf   ·   the job description                                    │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ ① PARSE                                    CODE · no model                   │
  │                                                                              │
  │    PyMuPDF · python-docx · text · local OCR fallback (Tesseract)             │
  │    → pages[] { text, char_start, char_end, page }                            │
  │    → quality flags: has_text_layer · ocr_used · is_empty · warnings          │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ ② THE MODEL              one call  →  exactly one llm_calls row              │
  │                                                                              │
  │    system prompt (versioned "p2")  +  your text                              │
  │    PII redaction  ← happens HERE, before the provider sees anything          │
  │                                                                              │
  │    returns STRUCTURED OUTPUT, and every item carries a quote:                │
  │      skills[]         { name,  quote }                                       │
  │      roles[]          { title, quote }                                       │
  │      years            { value, quote }                                       │
  │      education[]      { name,  quote }                                       │
  │      certifications[] { name,  quote }                                       │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ ③ LOCATE                          CODE · the quote locator                   │
  │                                                                              │
  │    find the quote in the real text, in four passes:                          │
  │      1 exact           "Node.js"                     → hit                   │
  │      2 case-insensitive "NODE.JS"                     → hit                  │
  │      3 folded          a wrapped PDF line, an em dash → hit                  │
  │      4 squeezed        bare line breaks, letter-spaced → hit                 │
  │                                                                              │
  │    every pass maps back through a per-character index, so the                │
  │    offsets it returns point at the ORIGINAL text — never at the              │
  │    folded form                                                               │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ ④ VERIFY                            CODE · no model                          │
  │                                                                              │
  │    • the claim must be inside its own quote                                  │
  │    • the number must be inside its own quote                                 │
  │    • the years claim: when the quote will not locate, the CODE               │
  │      finds the document's own line that states the number                    │
  └──────────────────────────────────────────────────────────────────────────────┘

   each claim lands in exactly one of two places:

    ┌──────────────────────────────┐                                           ┌──────────────────────────────────────┐
    │ CLAIM ACCEPTED               │                                           │ CLAIM EXCLUDED — never fatal         │
    │                              │                                           │                                      │
    │ → carried to the matcher     │                                           │ "Excluded 'Application Developer'    │
    │                              │                                           │  from skills: its claim is not       │
    │ → nothing is dropped         │                                           │  supported by its quote."            │
    │                              │                                           │                                      │
    │ → the report is built from   │                                           │ → NAMED in the report                │
    │   the accepted claims only   │                                           │ → does NOT spend the retry           │
    └──────────────────────────────┘                                           └──────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ ⑤ ONE REPAIR PASS — only for a bad TURN, never a bad claim                   │
  │                                                                              │
  │    trigger: provider error · parse error · schema error · years failed       │
  │    the retry names the KIND of claim that failed — never the text            │
  │    the retry never echoes the model's previous output                        │
  │    the strictness does not move on the retry                                 │
  └──────────────────────────────────────────────────────────────────────────────┘
```

Each chain works the same way:

1. **The model must cite a quote** for every single item — copied *character for character* from
   the source, including any `+`, em dashes and the document's own punctuation.
2. **The quote must locate.** A locator resolves it against the real text through four passes, in
   order: **exact** → **case-insensitive** → **folded** (whitespace collapsed, dashes unified — a
   PDF's wrapped line) → **squeezed** (whitespace and dashes removed entirely — a PDF's bare line
   breaks and letter-spaced headings). Each pass maps back through a per-character index, so the
   reported offsets always point at the **original** text. A squeezed hit that starts or ends
   *inside* a longer word is refused (`ABOUT ME` is not inside `ABOUT MEANING`).
3. **The claim must live inside its own quote.** "Application Developer" cannot be evidenced by a
   quote about Python.
4. **The number must live inside its own quote** — a claim of *"10 years"* is refused unless the
   quote actually says 10. "3+ years of Python" cannot evidence "10 years".
5. **The years claim** (your experience) is special: when the model's quote cannot be located, the
   chain resolves it **in code** — it finds the document's own line that states the number. Your CV
   says *"with 5+ years of experience"*, and that line is what gets cited. The code computes; the
   model explains.

**An item that cannot be evidenced is excluded — and named.** It is never a silent drop and never
fatal:

> `Excluded 'Application Developer' from skills: its claim is not supported by the quote it cited.`

That warning travels all the way to the report page ("What we could not place"). This is the rule
the whole product obeys: **the transcribe layer never guesses; the match layer never reads the
document; an analysis dies only when the document is unusable.**

**One repair pass.** If a turn comes back malformed (a provider error, a parse failure, a schema
violation, an unlocatable years claim), the chain asks once more. The retry names *the kind of claim
that failed* — never the document's text, never the model's own previous output — and asks for quotes
copied character for character. **The strictness does not move on the retry.** An exclusion, by
contrast, does *not* spend the retry: dropping one item is not a failure.

Before the text ever reaches a provider, identifiers are **redacted** (emails, IPs, card numbers,
MACs, URLs). Exactly one `llm_calls` row is written per model call — model, role, tokens, cost,
latency, and the error **class** if it failed (never the message).

### The whole flow — the six stages you watch

<!-- diagram:pipeline -->
```
  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ browser                                                                      │
  │                                                                              │
  │ POST /api/v1/documents        POST /api/v1/jobs                              │
  │ (multipart)                    { document_id, jd_text | jd_doc_id }          │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ apps/api                                            THE PUBLIC FACE          │
  │                                                                              │
  │   documents   sniff the real type from the BYTES · cap 10 MB while           │
  │               streaming · sha256 · write atomically (.part → fsync           │
  │               → os.replace) · a rejected upload leaves NOTHING on disk       │
  │                                                                              │
  │   sessions    a 256-bit token in an httpOnly cookie; the row stores only     │
  │               its SHA-256 · TWO clocks (idle 30 min · ceiling 2 h)           │
  │                                                                              │
  │   jobs        relay to the AI service · the SSE relay · the janitor          │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ apps/ai                                              THE BRAIN               │
  │                                                                              │
  │   /internal/jobs       create the row + push the job id to redis             │
  │   /internal/sessions   purge · usage · is-a-job-running · the jobs           │
  │   /admin/*             spend · latency · failures · the full run             │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ worker  (arq · its own container · a lease it renews in the back)            │
  │                                                                              │
  │   ① parsed-text            CODE    Reading the document                      │
  │   ② extract_profile        MODEL   Extracting your experience                │
  │   ③ extract_requirements   MODEL   Reading the job description               │
  │   ④ match                  CODE    Matching the skills                       │
  │   ⑤ score                  CODE    Scoring the match                         │
  │   ⑥ report                 CODE    Writing the report                        │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ every step → a job_events row (gap-free seq)  +  a redis pub/sub             │
  │                                                                              │
  │ browser ← SSE /events ← api relay (pub/sub, or a 2 s poll)                   │
  │ browser ← GET /result ← analyses.payload ← postgres                          │
  │ browser ← GET /download ← report.md / report.json                            │
  └──────────────────────────────────────────────────────────────────────────────┘
```

| # | Stage | What happens | Who does it |
|---|---|---|---|
| 1 | **Reading the document** | PDF / DOCX / TXT → text with page and character offsets. Image-only PDFs fall back to **local OCR** (Tesseract, inside the container — your file never leaves the machine). Quality flags record whether a text layer existed, whether OCR ran, whether the document was empty | **code** |
| 2 | **Extracting your experience** | the profile chain: skills, roles, years, education, certifications — each with a verified quote | **model** + code |
| 3 | **Reading the job description** | the requirements chain: skills, required flags, year minimums, certifications — each with a verified quote | **model** + code |
| 4 | **Matching the skills** | both sides are canonicalised against the 350-skill catalogue — **exact → alias → normalised**, no model — and compared | **code** |
| 5 | **Scoring the match** | the weighted formula, the factors, the band | **code** |
| 6 | **Writing the report** | certifications, the learning plan, the fit read and the resume tips (the manager's prose), then the **self-check gate** | **code + manager model** |

Step 4 produces **four buckets**, and the fourth one matters:

<!-- diagram:matcher -->
```
  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ CANONICALISE                       CODE · no model · no guessing             │
  │                                                                              │
  │   exact  →  alias  →  normalised                                             │
  │   "k8s" · "kube" · "kubernetes"       all → `kubernetes`                     │
  │   "postgresql" · "postgres" · "psql"  all → `postgresql`                     │
  │   "python 3.11"  → `python`   but  s3 · ec2 · k8s · oauth2 · c++             │
  │                           never fold (the fold stays narrow)                 │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ MATCH                    a match needs BOTH sides on the same skill          │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ matched  the JD asks, you have it        ✔ both sides                        │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ missing  the JD asks, you do not         ✖ only the JD                       │
  │                                                                              │
  │    → a REAL GAP: a course, a certification, a plan step, a tip               │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ excess   you have it, the JD never did   ✖ only you                          │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ unmapped — the FOURTH bucket                                                 │
  │                                                                              │
  │ free text that NEITHER side could place in the catalogue                     │
  │   → a question about OUR catalogue, not about you                            │
  │   → never a gap · never excess · never in the score's denominator            │
  │   → shown to you as "outside our catalogue"                                  │
  └──────────────────────────────────────────────────────────────────────────────┘
```

| Bucket | Meaning |
|---|---|
| `matched` | the JD asks for it, your document evidences it |
| `missing` | the JD asks for it, your document does not — **this is a gap** |
| `excess` | your document has it, the JD never asked — information, not a penalty |
| `unmapped` | **neither side could be placed in the catalogue** — a question about *our* catalogue, never a gap, never counted in the score's denominator |

### The score

<!-- diagram:score -->
```
  ┌──────────────────────────────────────────────────────────────────┐
  │ required_coverage → 55% of the score                             │
  │ nice_to_have      → 15% of the score                             │
  │ experience_fit    → 20% of the score   ← the only place the two  │
  │ cert_gate         → 10% of the score       deltas ever enter     │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ score = 100 × (the weighted sum)              CODE, every time   │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ strong    ≥ 75 AND no required gap AND the cert gate met         │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ moderate  ≥ 45                                                   │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ weak      everything else                                        │
  └──────────────────────────────────────────────────────────────────┘
```

```
required_coverage = matched(required) / total(required)
nice_to_have      = matched(nice)    / total(nice)
experience_delta  = clamp(years_required - years_evidence, -1, +1)
seniority_delta   = -1 over | 0 par | +1 under
cert_gate         = 1.0 if every required cert is held else 0.0
experience_fit    = clamp(1 - (max(0, experience_delta) + max(0, seniority_delta)) / 2, 0, 1)

score = 100 * (0.55*required_coverage + 0.15*nice_to_have + 0.20*experience_fit + 0.10*cert_gate)
band  = strong   if score >= 75 and no required gap and cert_gate == 1
        moderate if score >= 45
        weak     otherwise
```

`experience_fit` is the **only** place the two deltas enter the score. Meeting or exceeding the
requirement never subtracts anything — being over-qualified is not a gap. Every component is stored
next to the score, so the report can explain itself and the number is reproducible: the same input
scores the same, five times out of five.

### The self-check gate

Before anything is shown, six **deterministic** checks run in code:

| Check | Fails when |
|---|---|
| `schema` | the report does not validate against its schema |
| `evidence` | a gap cites a JD span that does not contain the requirement |
| `coverage` | a requirement is missing from the buckets, or counted twice |
| `arithmetic` | the displayed score ≠ the score recomputed from its own factors |
| `catalogue` | a course or certification is neither in the catalogue nor carries a source URL |
| `freshness` | a certification the report says you hold is undated or stale |

Then **one** repair pass, then an LLM critic on a **different** model (a model never judges its own
work). Still failing → the report **ships** with a `low confidence` badge naming the failed checks.
There is no infinite judge loop and no silently wrong report.

<!-- diagram:gate -->
```
  ┌──────────────────────────────────────────────────────────────────┐
  │ the report payload                                               │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ six deterministic checks                    CODE                 │
  │                                                                  │
  │ schema · evidence · coverage · arithmetic                        │
  │ · catalogue · freshness                                          │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ ONE repair pass                                                  │
  │                                                                  │
  │ (the catalogue repair only — it never invents evidence,          │
  │  never changes a number)                                         │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ the critic — a DIFFERENT model, never judging its own work       │
  └──────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────┐
  │ the report SHIPS                                                 │
  │                                                                  │
  │ low_confidence: true                                             │
  │ failed_checks: [ ... ]                                           │
  │ the doubt is VISIBLE                                             │
  └──────────────────────────────────────────────────────────────────┘
```

### The models — two roles, one token

| Role | Model | What it does |
|---|---|---|
| **manager** | `minimax/minimax-m3.1-flash` | plans, verifies, writes the fit read and the resume tips, acts as the judge |
| **worker** | `deepseek/deepseek-v4-pro` (hard steps) · `deepseek/deepseek-v4.1-flash-1017` (bulk) | executes the extraction briefs |

Both are reached through **OpenRouter with one token**. They speak the OpenAI API, so one provider
implementation covers both. The two jobs are genuinely different: the manager reasons over summaries
and structured objects and never wades through raw document text; the worker executes a spec and
never makes product decisions.

**The brief is the contract** (the worker gets no project context and needs none):

```
id · title · objective · inputs · output · acceptance · allowed_tools · budget · role
```

`allowed_tools` is enforced **in code**, not by a prompt line. The budget is a hard ceiling:
exceeding it produces a blocked task, not a runaway bill. Every model call is capped per job
(`AI_MAX_MODEL_CALLS_PER_JOB`, default 12) and per chain attempt (`AI_CHAIN_MAX_ATTEMPTS=2` → one
repair pass).

---

## What happens in the backend

### Three deployables, one repository

| Service | Owns | Never does |
|---|---|---|
| `apps/web` | All UI, routing, client state. A **pure REST client** — no API routes, no server actions doing backend work, no Prisma in the browser. | talk to the AI service directly (that would burn our model budget, and it has no auth) |
| `apps/api` | The public surface: sessions, uploads, job creation, the SSE relay, delete-on-leave, the janitor | import LangChain (`AD-002`) |
| `apps/ai` | Everything AI: parsing, the chains, matching, scoring, the report, the gate, the usage ledger — plus a **separate `worker` container** running the arq queue | import the API |

**Why the AI service is separate:** parsing and multi-step LLM calls take minutes, cost money and
can crash. They must never run inside a request handler, and a failure in them must never take the
API down. It is stateless — everything durable is in Postgres or on disk — so it can be restarted or
moved to its own host without touching the API.

### The request lifecycle

<!-- diagram:backend -->
```
  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ browser                                                                      │
  │                                                                              │
  │ the web app is a pure REST client — it never talks to the AI service         │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ apps/api                                            THE PUBLIC FACE          │
  │                                                                              │
  │   documents   sniff the real type from the BYTES · cap 10 MB while           │
  │               streaming · sha256 · write atomically (.part → fsync           │
  │               → os.replace) · a rejected upload leaves NOTHING on disk       │
  │                                                                              │
  │   sessions    a 256-bit token in an httpOnly cookie; the row stores only     │
  │               its SHA-256 · TWO clocks (idle 30 min · ceiling 2 h)           │
  │                                                                              │
  │   jobs        relay to the AI service · the SSE relay · the janitor          │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ apps/ai                                              THE BRAIN               │
  │                                                                              │
  │   /internal/jobs       create the row + push the job id to redis             │
  │   /internal/sessions   purge · usage · is-a-job-running · the jobs           │
  │   /admin/*             spend · latency · failures · the full run             │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ worker  (arq · its own container · a lease it renews in the back)            │
  │                                                                              │
  │   parse → chains → match → score → report → gate                             │
  └──────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────────┐
  │ postgres   api-owned: sessions · documents · session_audit                   │
  │            ai-owned:  jobs · job_events · tasks · task_reports               │
  │                      · verifications · decisions · chunks                    │
  │                      · analyses · llm_calls · skill_catalog                  │
  │ redis      the queue + the progress bus                                      │
  │ disk       data/uploads/{session_id}/  ·  data/artifacts/{job_id}/           │
  └──────────────────────────────────────────────────────────────────────────────┘
```

1. **Upload.** The API sniffs the real content type from the bytes, enforces the 10 MB cap *while
   streaming*, hashes the file, writes it atomically (`.part` → `fsync` → `os.replace`) and inserts
   a `documents` row. A **rejected upload leaves nothing on disk.** If no session exists yet, one is
   created — this is the first upload.
2. **Queue.** The API forwards the job to the AI service, which creates a `jobs` row and pushes the
   job id onto Redis. `202` + the id comes back immediately.
3. **Work.** The arq **worker** pops the job, claims a **lease** (renewed in the background), and
   runs the six-stage pipeline.
4. **Progress.** Every step appends a `job_events` row (gap-free `seq`, guaranteed by a per-job row
   lock) **and** publishes to Redis. The API relays that to the browser as **SSE**.
5. **Report.** The pipeline writes the `analyses` row, plus `report.md` / `report.json` and the
   intermediate artefacts under `data/artifacts/{job_id}/`.
6. **Leave.** `pagehide` → `navigator.sendBeacon` → `POST /api/v1/session/end` → the rows, the files
   and the folder are deleted, on **both** sides, and one PII-free audit row survives.

### The session — two clocks, and a hard delete

<!-- diagram:clocks -->
```
  ┌──────────────────────────────────────────────────────────────────────┐
  │ created_at → hard_expires_at   (2 h — the hard ceiling)              │
  │                                                                      │
  │                 ↑ NOTHING moves this                                 │
  │                                                                      │
  │ created_at → delete_after        (the idle deadline — 30 min)        │
  │                                                                      │
  │                 ↑ your activity slides it (the heartbeat, ≤1/3 min)  │
  └──────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────┐
  │ DELETE  ·  the rows  ·  the files  ·  the whole session folder       │
  │                                                                      │
  │ on BOTH sides — and then exactly ONE PII-free audit row survives:    │
  │   sha256(session id) · counts · tokens · cost · duration             │
  │   no filename · no text · no session id in the clear                 │
  └──────────────────────────────────────────────────────────────────────┘
```

| Clock | Default | Who moves it |
|---|---|---|
| **idle deadline** (`delete_after`) | 30 min | your activity, via the heartbeat |
| **hard ceiling** (`hard_expires_at`) | 2 h | **nobody** |

The cookie carries a random 256-bit token; the row stores only its **SHA-256**. The sweep waits while
an analysis is running, but an explicit "End session" never waits. Deletion is a **hard delete** —
rows and files, never a soft delete.

### The queue — the worker is not trusted, the database decides

<!-- diagram:queue -->
```
  ┌────────────────────────────────────────────────────────────────────┐
  │ queued  →  running  →  done                                        │
  │                                                                    │
  │ pop + claim        the handler returns                             │
  └────────────────────────────────────────────────────────────────────┘

  ┌────────────────────────────────────────────────────────────────────┐
  │ the worker DIES (the lease expires)                                │
  │                                                                    │
  │ the sweeper requeues it ONCE, on a fresh arq id                    │
  │                                                                    │
  │ no budget left → failed: "The analysis was interrupted twice."     │
  └────────────────────────────────────────────────────────────────────┘

  ┌────────────────────────────────────────────────────────────────────┐
  │ the queue message is LOST                                          │
  │                                                                    │
  │ the sweeper requeues it ONCE, on a fresh arq id                    │
  │                                                                    │
  │ no budget left → failed:                                           │
  │ "The analysis could not start because the                          │
  │  queue lost the job."                                              │
  └────────────────────────────────────────────────────────────────────┘
```

| Failure | What happens |
|---|---|
| the worker dies mid-job | the lease expires → the sweeper **requeues it once** → a second failure ends it with *"The analysis was interrupted twice."* |
| the queue **message is lost** | the sweeper notices the row is `queued` but the queue says otherwise → it requeues on a **fresh** arq id (the old id's key can outlive the message and block recovery for a day) → with no budget left, it ends with *"The analysis could not start because the queue lost the job."* |
| Redis itself is unreadable | **nothing fails** — a live message and a lost one are indistinguishable, and failing a job because the queue blinked would cost the user a whole analysis |

Terminal writes are **conditional `UPDATE`s** (`WHERE status = 'running'`), so the database — not a
stale in-memory row — decides who owns the job.

### The database — one database, one owner per table

| Service | Tables |
|---|---|
| `apps/api` | `sessions`, `documents`, `session_audit` |
| `apps/ai` | `jobs`, `job_events`, `tasks`, `task_reports`, `task_verifications`, `decisions`, `chunks`, `analyses`, `llm_calls`, `skill_catalog` |

One Postgres (`gapfinder`), but **two Alembic projects** with namespaced version tables
(`alembic_version` and `alembic_version_ai`) — so the two trees can never fight over one row.
The API never reads the AI's tables; it asks over HTTP.

### Where things live

| Path | What | Git |
|---|---|---|
| `data/uploads/{session_id}/` | your uploaded files | ignored |
| `data/artifacts/{job_id}/` | extracted text, profile, match table, `report.md`, `report.json` | ignored |
| `data/logs/` | structured JSON logs | ignored |

**No S3, no MinIO, no third-party observability.** The storage layer is an interface with a local
implementation, so a later `s3` one is a swap, not a rewrite. Usage tracking lives in our own
`llm_calls` table and our own `/ops` page — **nothing leaves your machine**, and LangSmith tracing
is pinned off in compose so it stays off.

### The catalogue

**350 skills**, **757 aliases**, **203 courses** (199 free), **37 certifications**, across 14
categories — committed as data in the repo, seeded with an idempotent upsert, and **never fetched
from the web**. Aliases are the point: `k8s`, `js`, `node`, `postgres`, `ml`, `tf`, `ts`, `next.js`
all resolve to the same canonical skill. Canonicalisation is **exact → alias → normalised**, in that
order, with a narrow version fold (`python 3.11` → `python`, but `s3`, `ec2`, `k8s`, `oauth2` and
`c++` never fold).

The catalogue is **data, not a migration**: `alembic downgrade base` destroys it, and an empty
catalogue once produced a false *"strong match"* for everything. So the seed is part of both the dev
start and the production release.

---

## The stack

| Piece | What |
|---|---|
| `apps/web` | Next.js (T3-style) — a pure REST client, no backend code in the browser |
| `apps/api` | FastAPI — sessions, uploads, SSE progress, delete-on-leave, the janitor |
| `apps/ai` | FastAPI + LangChain — the **manager (MiniMax) / worker (DeepSeek)** pipeline, the self-check gate, the usage ledger |
| infra | Docker Compose: PostgreSQL 17 + pgvector, Redis 7, api, ai, worker, web. Local disk for files. No S3. |
| models | both roles reach **OpenRouter** with **one token**: `minimax/minimax-m3.1-flash` plans and verifies, `deepseek/deepseek-v4-pro` extracts and matches |
| catalogue | 350 skills with their aliases, 203 courses and 37 certifications — seeded, versioned, offline |
| CI | a **golden dataset** of 22 labelled resume/JD pairs runs with **no API key** and fails the build when a metric drops below the recorded baseline (match recall, match precision, citation correctness, label agreement, checks agreement, score stability) |

---

## Local start

One command brings the whole stack up — **migrate → seed → start**, exactly like the production
release. See [`docs/SETUP.md`](docs/SETUP.md) for the environment and
[`docs/tasks/README.md`](docs/tasks/README.md) for the board.

```powershell
copy .env.example .env      # fill in the MiniMax + DeepSeek keys
./scripts/dev.ps1            # build, migrate both schemas, seed the catalogue, start, wait
```

Then: the web app on <http://localhost:3000>, the api on <http://localhost:8000/api/v1/health>, the
ai service on <http://localhost:8001/health>. The production overlay and its runbook are in
[`docs/RUNBOOK.md`](docs/RUNBOOK.md).

---

## Read this first

**[`AGENTS.md`](AGENTS.md)** — the operating contract. Read it completely before doing anything.

| Question | File |
|---|---|
| What are we building? | [`docs/PLAN.md`](docs/PLAN.md) |
| How is it put together? | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| What are the tables? | [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) |
| What endpoints exist? | [`docs/API.md`](docs/API.md) |
| How do the manager and worker interact? | [`docs/AGENT_PROTOCOL.md`](docs/AGENT_PROTOCOL.md) |
| How is the quality measured? | [`docs/EVAL.md`](docs/EVAL.md) |
| How do I run it locally? | [`docs/SETUP.md`](docs/SETUP.md) |
| How do I run it in production? | [`docs/RUNBOOK.md`](docs/RUNBOOK.md) |
| Why did we choose this? | [`docs/DECISIONS.md`](docs/DECISIONS.md) |
| What do the words mean? | [`docs/GLOSSARY.md`](docs/GLOSSARY.md) |
| What should I work on? | [`docs/tasks/README.md`](docs/tasks/README.md) — the board and the quests |

---

## Rules that are not negotiable

- The browser never talks to the AI service directly.
- The LLM never computes the score — code computes it, the model explains it.
- The API never imports LangChain; the AI service never imports the API.
- No user data is ever committed, logged, or pasted into a doc.
- Every model call is recorded in our own `llm_calls` table (model, tokens, cost, latency).
- A claim that cannot be evidenced is **excluded and named** — never guessed, never silently
  dropped.
