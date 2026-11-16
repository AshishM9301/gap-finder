# Q5 · Truth & clarity

- **status:** open
- **goal:** the product tells the user the truth about what it knows. An analysis of a **real**
  resume finishes instead of dying on one badly-spelled line, nothing the user wrote disappears
  from the report, and the loader says what is happening while it happens.

## Why this quest exists

On 2026-11-16 a user's PDF resume failed four times in a row. The cause was not the model, the key
or the `.env` — the container was calling the configured `deepseek/deepseek-v4-pro` through
OpenRouter, and the model read the PDF correctly. Three things in **our** code turned a readable
document into a dead end:

1. the **quote locator** matched with `full_text.find(quote)` — an exact substring — so a correct
   quote from a **wrapped** PDF line ("…dependencies (custom SDKs,\ndeep-link customisation)…") was
   rejected as "not in the document", and an em dash (U+2014) was not a hyphen;
2. the **profile prompt** told the model to *"normalise skill names"*, which contradicts the
   validator that requires the claim to be a verbatim substring of its own quote (the JD prompt
   says the opposite: *"keep skill names as written"*);
3. the **repair prompt** told the model to change the *quote* to fit the *claim*, so the retry
   pushed the quote out of the document — and **one unsupported item out of ~15 killed the whole
   analysis** after two calls and ~14 500 tokens.

The diagnosis is in [`docs/tasks/T-047-the-chain-must-survive-a-real-resume.md`](../tasks/T-047-the-chain-must-survive-a-real-resume.md)
("Research notes"). Two unrelated models (`deepseek-v4-pro` and `deepseek-v4.1-flash-1017`)
produced **the same** rejected claim on the same document — the driver is the prompt, not the model.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-047 | The chain must survive a real resume (the quote locator, the two prompts, the exclusion policy) | done | T-024, T-025 |
| T-050 | The years claim must not kill the analysis (T-047's remainder) | ready | T-047 |
| T-048 | Nothing vanishes: the report shows what the catalogue could not name | ready | T-047, T-033 |
| T-049 | The loader tells the truth (the pulse, the current step, the shape of what is coming) | ready | T-040 |

## Acceptance

- A resume-shaped document — wrapped lines, an em dash, `Postgres` / `K8s` / `JS`, a job title
  that could be mistaken for a skill, and one skill outside the catalogue — produces a **report**,
  and every claim in it is inside its own quote.
- A skill the catalogue does not know is shown to the user as **"outside our catalogue"** — never as
  a gap, never as excess, never invisible.
- The score states what it was computed over ("4 of the 5 requirements we could resolve").
- While an analysis runs, the page says **what is happening now**, keeps moving, and shows the
  shape of what is coming — and the failure state arrives in the same frame.

## Notes

- The **lower half of the product is already right**: the catalogue's aliases cover the common
  abbreviations (`k8s`, `js`, `node`, `postgres`, `ml`, `tf`, `ts`, `next.js`), the canonicaliser
  does exact → alias → normalised deterministically, and the matcher already has a four-bucket
  table (`matched` / `missing` / `unmapped` / `excess`) whose own docstring says *"an unmapped
  requirement is a question, not a gap"*. **The defect is above it, in the extraction chain, and in
  the report's payload.**
- The rule the whole product should obey: **the transcribe layer never guesses; the match layer
  never reads the document.** And: **an analysis dies only when the document is unusable — an item
  that cannot be evidenced is excluded, and the exclusion is visible.**
- The privacy promise is already exact (*"nothing was kept"*). The **honesty** promise should be
  as exact: every statement in the report traces to a line in the document, and anything we could
  not trace or could not name is shown rather than dropped.
