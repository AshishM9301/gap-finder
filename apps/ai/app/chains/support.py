"""Shared machinery for the evidence-first chains: pages, truncation, quote→span resolution, ledger.

Both `extract_profile` and `extract_requirements` use this so the citation rules cannot drift.
"""

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from time import perf_counter

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.cost import estimate_cost
from app.db.models import LLMCall
from app.llm.caller import provider_for, row_role
from app.llm.registry import Role
from app.observability.usage import record_llm_call
from app.parsers.base import detect_sections
from app.schemas.profile import Evidence


class EvidenceError(RuntimeError):
    """A citation problem. The message is static and never contains the document's text."""


class ChainBudgetExceeded(RuntimeError):
    """The job has no model calls left. Fixed message: never a number the user did not ask for."""


BUDGET_MESSAGE = "The analysis has used its model-call allowance."

REPAIR_PROMPT = (
    "Your previous answer could not be used: {reason} "
    "The claim that failed: {claim}. "
    "Answer again with the same schema. Copy every quote character for character from the document "
    "- including any '+' sign and the document's own punctuation - and if a quote does not contain "
    "the claim, change the CLAIM to what the quote actually says: never invent, extend or rewrite "
    "a quote to fit a claim, and write every name exactly as the document spells it."
)

#: The JD chain names a **line**, never a quote (T-068) — the repair instruction must match it.
REPAIR_PROMPT_LINES = (
    "Your previous answer could not be used: {reason} "
    "The claim that failed: {claim}. "
    "Answer again with the same schema. Give the number printed beside the document line that "
    "states the claim - the [[section: ...]] annotation lines carry no number - and write every "
    "name exactly as the document spells it. If the document does not state the claim, leave that "
    "item out: never invent one."
)


class RetryableFailure(Exception):
    """One bad model turn — the shape the chains give a retry.

    `message` is a fixed, user-safe sentence. It is the only thing the repair prompt re-sends: the
    model's own output and the document's text never enter the next prompt (`T-029c`). `claim` names
    the **kind** of claim that failed (never the document's text), so the repair prompt can say
    which one it was (T-050).
    """

    def __init__(self, message: str, *, claim: str = "answer") -> None:
        super().__init__(message)
        self.message = message
        self.claim = claim


def chain_attempts() -> int:
    """Total attempts per extraction. 1 disables the retry; the default is one retry (`T-029c`)."""
    return max(1, get_settings().ai_chain_max_attempts)


async def ensure_model_budget(db: AsyncSession, job_id: uuid.UUID) -> None:
    """Refuse a call the job cannot afford. The retry spends from the same allowance."""
    limit = get_settings().ai_max_model_calls_per_job
    spent = await db.scalar(
        select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
    )
    if (spent or 0) >= limit:
        raise ChainBudgetExceeded(BUDGET_MESSAGE)


def repair_messages(
    messages: list[BaseMessage], failure: RetryableFailure, *, quote_based: bool = True
) -> list[BaseMessage]:
    """The same request plus one fixed sentence saying what went wrong, and which claim.

    The CV chains quote; the JD chain names a line (T-068). Each gets the instruction its own
    contract can satisfy; neither ever echoes the model's output or the document (T-029c).
    """
    template = REPAIR_PROMPT if quote_based else REPAIR_PROMPT_LINES
    return [
        *messages,
        HumanMessage(content=template.format(reason=failure.message, claim=failure.claim)),
    ]


def exclusion_warning(kind: str, label: str) -> str:
    """The warning for a dropped item. A silent drop is the same sin as a silent gap (T-047).

    It names the **claim** (the user's own words, in their own payload) and the bucket it was
    dropped from; the quote itself is never echoed, so a bad citation cannot reach the user or the
    ledger.
    """
    return f"Excluded {label!r} from {kind}: its claim is not supported by the quote it cited."


def coverage_warning(kind: str, label: str) -> str:
    """The warning for an item the deterministic scan found and the model did not list (T-068).

    A dropped requirement is a missed gap — the user is told they are ready for a job they are not.
    The item is added from the document's own span and named here, so the addition is visible.
    """
    return f"Added {label!r} to {kind}: the document names it, the model did not list it."


def judgement_warning(kind: str, label: str, trigger: str, *, reason: str) -> str:
    """The warning for an ambiguous item the judgement did not keep (T-066).

    `reason` is `"negated"` (the sentence denies the claim) or `"unanswered"` (the call failed or
    skipped it). The claim is named in the user's own payload; the sentence is never echoed.
    """
    if reason == "negated":
        detail = f"the sentence around it denies it ({trigger})"
    else:
        detail = f"it sits in an ambiguous sentence ({trigger}) the judgement did not resolve"
    return f"Excluded {label!r} from {kind}: {detail}."


# --- the ambiguity triage (T-066) ----------------------------------------------------------------
#
# A deterministic scan (and a quote matcher) reads a string, not a sentence: "I have never used
# Kubernetes" and "Kubernetes Studio (my employer)" both contain the name. The triage marks the
# spans a rule cannot decide; **one** small model call then judges exactly those, and a verdict of
# `negated` (or no verdict at all) drops the item and names it — never guesses.

NEGATION_TRIGGER = "negation"
EMPLOYER_TRIGGER = "employer"
TITLE_TRIGGER = "title"

#: Phrases that carry a negation word but deny nothing. Removed before the negation pattern runs, so
#: "not only", "not just" and "not sure" do not make an ordinary sentence ambiguous.
_NEGATION_FALSE_FRIENDS = (
    "not only",
    "not just",
    "not merely",
    "not to mention",
    "whether or not",
    "no doubt",
    "no matter",
    "not sure",
    "nothing but",
)

#: A negation is a **word**, never a substring: `not` inside `notable` denies nothing.
_NEGATION = re.compile(
    r"\b(?:never|no|none|nothing|nobody|neither|nor|not|without|cannot|can't|won't|"
    r"don't|doesn't|didn't|isn't|aren't|wasn't|weren't|haven't|hasn't|hadn't|"
    r"wouldn't|shouldn't|couldn't|unfamiliar|lacks?|lacking)\b",
    re.IGNORECASE,
)

#: An organisation marker, **capitalised on purpose**: "React Native Studio" and "Acme Systems" are
#: names, while "our systems" and "the group" are ordinary prose. Case-sensitive is the narrow rule.
_EMPLOYER_MARKER = re.compile(
    r"\b(?:Inc|Ltd|LLC|LLP|GmbH|Corp|Corporation|Company|Consulting|Agency|Labs?|"
    r"Studios?|Systems|Solutions|Technologies|Group|Partners|Associates|Holdings)\b"
)
_MY_EMPLOYER = re.compile(r"\bmy employer\b", re.IGNORECASE)

#: Title-level words. `engineer` and `developer` are deliberately **not** here: they are the common
#: case, and treating every engineer line as ambiguous would make the judgement call the whole scan.
_TITLE = re.compile(
    r"\b(?:senior|sr|junior|jr|lead|principal|staff|head|chief|director|manager|intern|"
    r"architect|president|vp|cto|ceo)\b",
    re.IGNORECASE,
)

#: What ends a sentence for the triage's scope. A newline ends the unit a claim sits in.
_SENTENCE_END = ".!?\n"


@dataclass(frozen=True)
class Ambiguous:
    """A span a deterministic rule cannot decide, with the sentence that made it ambiguous."""

    start: int
    end: int
    sentence: str
    trigger: str


def sentence_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    """The sentence around a span: from the previous terminator to the next one, inclusive.

    The bounds are the document's own offsets, so the judgement call can quote the sentence and the
    report can still point at the span. Whitespace at the edges is trimmed, the terminator kept.
    """
    begin = max(0, min(len(text), start))
    while begin > 0 and text[begin - 1] not in _SENTENCE_END:
        begin -= 1
    while begin < end and text[begin].isspace():
        begin += 1

    stop = max(begin, min(len(text), end))
    while stop < len(text) and text[stop] not in _SENTENCE_END:
        stop += 1
    if stop < len(text):
        stop += 1
    while stop > end and text[stop - 1].isspace():
        stop -= 1
    return begin, stop


def ambiguity_trigger(sentence: str) -> str | None:
    """Which deterministic rule makes this sentence ambiguous, or `None`.

    Order matters and is fixed: negation, then an employer name, then a title-level word. The same
    sentence always gets the same trigger — no model is consulted here.
    """
    lowered = sentence.lower()
    for phrase in _NEGATION_FALSE_FRIENDS:
        lowered = lowered.replace(phrase, " ")
    if _NEGATION.search(lowered):
        return NEGATION_TRIGGER
    if _EMPLOYER_MARKER.search(sentence) or _MY_EMPLOYER.search(sentence):
        return EMPLOYER_TRIGGER
    if _TITLE.search(sentence):
        return TITLE_TRIGGER
    return None


def ambiguous_span(
    text: str, start: int, end: int, *, max_context_chars: int | None = None
) -> Ambiguous | None:
    """The span and its sentence when a rule cannot decide it; `None` for an ordinary sentence.

    The sentence is capped (a text layer can have no terminator for a whole page): the window keeps
    the span and the trigger, so the prompt stays small. The cap is a setting, not a judgement.
    """
    begin, stop = sentence_bounds(text, start, end)
    limit = max_context_chars or get_settings().ambiguity_context_chars
    if stop - begin > limit:
        begin = max(begin, start - limit // 3)
        stop = min(stop, begin + limit)
        if stop < end:
            stop = end
            begin = max(0, stop - limit)
        while begin < end and text[begin].isspace():
            begin += 1
        while stop > end and text[stop - 1].isspace():
            stop -= 1

    sentence = text[begin:stop]
    trigger = ambiguity_trigger(sentence)
    if trigger is None:
        return None
    return Ambiguous(start=start, end=end, sentence=sentence, trigger=trigger)


@dataclass(frozen=True)
class Page:
    text: str
    start: int
    end: int
    source: str
    number: int | None


def pages_from_documents(documents: list[Document]) -> tuple[list[Page], str]:
    pages: list[Page] = []
    cursor = 0

    for index, document in enumerate(documents):
        text = document.page_content
        if not text:
            continue
        if pages:
            cursor += 2  # the "\n\n" join
        start = cursor
        cursor += len(text)
        pages.append(
            Page(
                text=text,
                start=start,
                end=cursor,
                source=str(document.metadata.get("source") or "document"),
                number=int(document.metadata.get("page") or index + 1),
            )
        )

    return pages, "\n\n".join(page.text for page in pages)


#: The label line a section renders as in the **model's** copy of the document (T-062). The double
#: brackets are deliberately not prose: they cannot be confused with the document's own formatting,
#: and they never appear in `full_text`, which is what the quote locator searches.
SECTION_LABEL_TEMPLATE = "[[section: {label}]]"
SECTION_LABEL_LINE = re.compile(r"^\[\[section: .*\]\]\n", re.MULTILINE)


def labelled_text(text: str) -> str:
    """The document as the model should read it: its body **verbatim**, labelled per section.

    Two artifacts, never one (T-062): `pages`/`full_text` stay byte-for-byte the document — that is
    what `resolve_evidence` searches, and inserting labels there would shift every offset and make a
    quoted heading unresolvable. The labels are inserted here, at the start of each heading's line,
    so stripping the label lines returns the verbatim text exactly and every section's body is the
    document's own words.

    Call it with the text the model will **actually receive** — the `read_window` prefix (T-063),
    never the whole document — so a heading in the part that was not read is not claimed, and the
    cut point does not move because of a label.

    A text with no detected heading is returned unchanged.
    """
    sections = detect_sections(text)
    if not sections:
        return text

    parts: list[str] = []
    cursor = 0
    for section in sections:
        if section.start > cursor:
            parts.append(text[cursor : section.start])
        parts.append(SECTION_LABEL_TEMPLATE.format(label=section.label) + "\n")
        cursor = section.start
    parts.append(text[cursor:])
    return "".join(parts)


def strip_section_labels(text: str) -> str:
    """The labelled text minus its label lines — byte-for-byte the text it was built from."""
    return SECTION_LABEL_LINE.sub("", text)


# --- the span budget (T-063) --------------------------------------------------------------------

#: The breaks a cut may land on, safest first: a paragraph, a **line**, a sentence, a space. A line
#: is the unit that carries a claim ("Kubernetes, Helm"), so it comes before the sentence break.
_CUT_MARKERS = ("\n\n", "\n", ". ", " ")


@dataclass(frozen=True)
class ReadWindow:
    """The prefix of a document a chain hands the model, and what it left unread (T-063).

    The window is always a **prefix**: a cut in the middle would hand the model a document with a
    hole, and a hole cannot be described to the user. The cut lands **between sections** — the unit
    that carries a claim (T-062) — and, when one section is bigger than the whole budget, between
    its **lines**. A line that states a skill is therefore never half-read.
    """

    text: str
    dropped_chars: int
    #: The sections left out **whole**, by their own labels.
    dropped_sections: tuple[str, ...] = ()
    #: The span the cut fell inside: a section's label, `""` for the opening (the name and contact
    #: lines before the first heading), or `None` when nothing was cut in half.
    cut_section: str | None = None

    @property
    def truncated(self) -> bool:
        return self.dropped_chars > 0

    def warnings(self, *, document: str = "the document") -> list[str]:
        """How much was not read, and of what kind — never a silent cut (T-063).

        The first line keeps the `document_truncated:<n>` shape `docs/API.md` §4 documents, so the
        amount stays machine-readable. The rest name the **unit**, because "some of it was cut"
        does not tell a user whether the skills section survived.
        """
        if not self.truncated:
            return []

        lines = [f"document_truncated:{self.dropped_chars}"]
        if self.cut_section is not None:
            where = f"the section {self.cut_section!r}" if self.cut_section else "the opening"
            lines.append(f"document_unread:the end of {where} in {document} was not read")
        if self.dropped_sections:
            count = len(self.dropped_sections)
            noun = "section" if count == 1 else "sections"
            verb = "was" if count == 1 else "were"
            names = ", ".join(self.dropped_sections)
            lines.append(
                f"document_unread:{count} whole {noun} of {document} {verb} not read ({names})"
            )
        if len(lines) == 1:
            lines.append(f"document_unread:the end of {document} was not read")
        return lines


def _spans(full_text: str) -> list[tuple[int, int, str]]:
    """The document as contiguous spans: the opening, then one per detected section (T-062)."""
    starts = [0]
    labels = [""]
    for section in detect_sections(full_text):
        if section.start <= 0:
            labels[0] = section.label
            continue
        starts.append(section.start)
        labels.append(section.label)
    ends = [*starts[1:], len(full_text)]
    spans = [
        (start, end, label)
        for start, end, label in zip(starts, ends, labels, strict=True)
        if end > start
    ]
    return spans or [(0, len(full_text), "")]


def _cut_within(text: str, floor: int, limit: int) -> int:
    """The last break of the safest kind before `limit`, never inside a word.

    `floor` is where the span being read starts: a cut before it would belong to a span that was
    already handled. A cut is first sought past the window's midpoint (a window that reads almost
    nothing is worse than a slightly long one), then anywhere after `floor`, and only a document
    with no break at all falls back to a word boundary.
    """
    window = text[:limit]
    for minimum in (max(floor, limit // 2), floor):
        for marker in _CUT_MARKERS:
            cut = window.rfind(marker)
            if cut > minimum:
                return cut

    index = limit
    while (
        index > floor and index < len(text) and text[index - 1].isalnum() and text[index].isalnum()
    ):
        index -= 1
    return index if index > floor else limit


def read_window(full_text: str, limit: int) -> ReadWindow:
    """The part of `full_text` the model reads when the budget is `limit` characters (T-063).

    Three cases:

    1. the document fits — read **whole**, byte for byte (the pre-T-063 path for a short document);
    2. it does not and it has sections — whole sections are read in document order until the budget
       is spent; the section that crosses it is cut at a line break, and every later section is
       left out whole and named;
    3. it does not and it has no sections — the cut is a paragraph, line, sentence or space break.

    In every case what the model gets is contiguous text the document really contains, so a quote
    it reads is a quote a page can show. The budget is in **characters** only because that is what
    the provider bills and the prompt carries; the unit of the cut is a section, not a count.
    """
    if limit <= 0:
        return ReadWindow(text="", dropped_chars=len(full_text))

    spans = _spans(full_text)
    read_end = 0
    cut_section: str | None = None

    for start, end, label in spans:
        if end <= limit:
            read_end = end
            continue
        cut = _cut_within(full_text, start, limit)
        if cut > read_end:
            read_end = cut
            cut_section = label
        break

    if read_end >= len(full_text):
        return ReadWindow(text=full_text, dropped_chars=0)

    named = any(label for _start, _end, label in spans)
    if cut_section is not None and not named:
        # A document with no heading has no "opening" to name: the whole thing is one body.
        cut_section = None

    dropped = tuple(label for start, _end, label in spans if start >= read_end and label)
    return ReadWindow(
        text=full_text[:read_end],
        dropped_chars=len(full_text) - read_end,
        dropped_sections=dropped,
        cut_section=cut_section,
    )


def tokens_from_message(message: AIMessage | None) -> tuple[int, int]:
    if message is None:
        return 0, 0
    usage = getattr(message, "usage_metadata", None) or {}
    return int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)


def resolve_evidence(quote: str, pages: list[Page], full_text: str) -> Evidence:
    """Find the quote's real span in the document, and never guess beyond tolerance.

    Three passes, in this order:

    1. **exact** — the quote is a verbatim substring;
    2. **case-insensitive** — the model changed the capitalisation;
    3. **folded** — the quote differs only in **whitespace amount** (a PDF text layer wraps lines,
       so a quote that reproduces a wrapped sentence on one line is still the document's own words)
       or in **dash characters** (`Web Spiders — Kolkata` vs `Web Spiders - Kolkata`);
    4. **squeezed** — the quote differs in whitespace **presence**: the text layer puts every run on
       its own line and letter-spaces a heading (`A B O U T  M E`), and the model joins them with no
       separator at all (`KIITJul 2017`, `ABOUT ME`).

    Each pass searches a comparison form and maps the hit back through a per-character index, so the
    returned offsets always point at the **original** text — the span the report shows is the
    document's, not a normalised copy. A quote that is absent even then is rejected: the tolerance
    must not become "accept anything". The squeezed pass also refuses a hit that starts or ends
    **inside a word** of the original (`ABOUT ME` is not inside `ABOUT MEANING`).
    """
    index = full_text.find(quote)
    if index == -1:
        index = full_text.lower().find(quote.lower())
    if index != -1:
        return _evidence(index, index + len(quote), pages)

    folded_quote, _ = _folded(quote)
    if folded_quote:
        folded_text, origin = _folded(full_text)
        cursor = 0
        while True:
            found = folded_text.find(folded_quote, cursor)
            if found == -1:
                break
            start = origin[found]
            end = origin[found + len(folded_quote) - 1] + 1
            if _edges_are_words(full_text, start, end, quote):
                return _evidence(start, end, pages)
            cursor = found + 1

    squeezed_quote, _ = _folded(quote, drop_separators=True)
    if squeezed_quote:
        squeezed_text, origin = _folded(full_text, drop_separators=True)
        cursor = 0
        while True:
            found = squeezed_text.find(squeezed_quote, cursor)
            if found == -1:
                break
            start = origin[found]
            end = origin[found + len(squeezed_quote) - 1] + 1
            if _edges_are_words(full_text, start, end, quote):
                return _evidence(start, end, pages)
            cursor = found + 1

    # The quote is document content: never echo it.
    raise EvidenceError("The model cited evidence that is not in the document.")


#: Every dash a document might use — the ASCII hyphen included, so the squeezed form can drop it
#: (a word hyphenated across a line break: `deep-\nlink` is one word to the model).
_DASHES = "-\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"


def _fold_char(character: str) -> str:
    if character in _DASHES:
        return "-"
    lowered = character.lower()
    # `str.lower()` can expand (e.g. 'İ'); keep one character per input character so the index
    # map stays 1:1 with the original text.
    return lowered if len(lowered) == 1 else character


def _folded(text: str, *, drop_separators: bool = False) -> tuple[str, list[int]]:
    """The comparison form of `text` and, per folded position, its index in the original.

    With `drop_separators`, whitespace and dashes are **removed** (the squeezed form); without it,
    a whitespace run collapses to one space and a dash becomes `-` (the folded form).
    """
    parts: list[str] = []
    origin: list[int] = []
    index = 0
    length = len(text)
    while index < length:
        character = text[index]
        if character.isspace():
            start = index
            while index < length and text[index].isspace():
                index += 1
            if not drop_separators:
                parts.append(" ")
                origin.append(start)
            continue
        if drop_separators and character in _DASHES:
            index += 1
            continue
        parts.append(_fold_char(character))
        origin.append(index)
        index += 1
    return "".join(parts), origin


def _edges_are_words(full_text: str, start: int, end: int, quote: str) -> bool:
    """Is this match word-safe? A squeezed match can run into a neighbouring word.

    `ABOUT ME` squeezes to `aboutme`, which is a prefix of `ABOUT MEANING` — the original's edges
    say so (the character after the match, and the quote's own last character, are both letters),
    and the hit is refused.
    """
    trimmed = quote.strip()
    if not trimmed:
        return False
    if trimmed[0].isalnum() and start > 0 and full_text[start - 1].isalnum():
        return False
    return not (trimmed[-1].isalnum() and end < len(full_text) and full_text[end].isalnum())


def _evidence(start: int, end: int, pages: list[Page]) -> Evidence:
    page = next(
        (candidate for candidate in pages if candidate.start <= start < candidate.end), None
    )
    return Evidence(
        artifact=page.source if page else pages[0].source,
        span=f"chars {start}-{end}",
        char_start=start,
        char_end=end,
        page=page.number if page else None,
    )


def require_in_quote(claim: str, quote: str) -> None:
    if claim.strip().lower() not in quote.lower():
        raise EvidenceError("The cited evidence does not support the claim.")


_ONES = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def number_forms(value: float) -> set[str]:
    """Every way a number can be written in a document: digits and words.

    A CV says "five years of experience" as often as "5 years", and a JD says "three plus
    years". The evidence must be allowed to spell the number out.
    """
    forms = {str(value)}
    if float(value).is_integer():
        whole = int(value)
        forms.add(str(whole))
        if 0 <= whole <= 99:
            if whole < 20:
                forms.add(_ONES[whole])
            else:
                tens, rest = divmod(whole, 10)
                word = _TENS[tens]
                forms.add(f"{word}-{_ONES[rest]}" if rest else word)
        if whole == 100:
            forms.add("hundred")
    return {form.lower() for form in forms if form}


def _has_number(quote: str) -> bool:
    """True when the quote contains a number, written as a digit or as a word."""
    lowered = quote.lower()
    if any(char.isdigit() for char in quote):
        return True
    words = set(re.findall(r"[a-z]+", lowered))
    known = set(_ONES) | {word for word in _TENS if word} | {"hundred", "thousand"}
    return bool(words & known)


def require_number(quote: str, value: float | None = None) -> None:
    """The quote must carry the number.

    Two levels:
    * with no `value`: the quote must contain **a** number — the evidence for a *total* years of
      experience, which is an inference (dates, a stated range) and has no single source line.
    * with a `value`: the quote must contain **that** number. A JD's minimum is a literal the JD
      states, so "3+ years of Python" cannot be the evidence for a claim of 10 years — the number
      has to be in the quote, or the claim is not supported by its own evidence.

    The number may be written as a digit ("5 years") **or as a word** ("five years") — a live
    extraction of a CV that says "five years of experience" must not be rejected for that.
    """
    if not _has_number(quote):
        raise EvidenceError("The numeric requirement has no numeric source.")
    if value is None:
        return
    lowered = quote.lower()
    if not any(form in lowered for form in number_forms(value)):
        raise EvidenceError("The cited evidence does not state the claimed number.")


#: Words that make a line a *years* statement rather than any old number ("Python 3.11").
_YEARS_HINT = re.compile(r"\b(years?|yrs?|experience)\b", re.IGNORECASE)


def _line_bounds(text: str, index: int) -> tuple[int, int]:
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    if end == -1:
        end = len(text)
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def find_number_span(full_text: str, pages: list[Page], value: float) -> Evidence | None:
    """The document's own line that states `value` — the last resort for a years claim (T-050).

    The model explains, the code computes: when the model's quote cannot be located, the chain looks
    for **the number itself** (`5`, `5+`, `five`) and cites the line it stands on. A line that also
    talks about years or experience wins over any other; otherwise the first occurrence in document
    order, so the result is deterministic. The span is the document's text, and it is checked to
    carry the number before it is returned.
    """
    forms = sorted(number_forms(value), key=len, reverse=True)
    if not forms:
        return None
    pattern = re.compile(
        r"(?<![\w.])(?:" + "|".join(re.escape(form) for form in forms) + r")(?![\w.])",
        re.IGNORECASE,
    )
    matches = list(pattern.finditer(full_text))
    if not matches:
        return None

    chosen = matches[0]
    for match in matches:
        start, end = _line_bounds(full_text, match.start())
        if _YEARS_HINT.search(full_text[start:end]):
            chosen = match
            break

    start, end = _line_bounds(full_text, chosen.start())
    require_number(full_text[start:end], value)
    return _evidence(start, end, pages)


def resolve_years(quote: str, pages: list[Page], full_text: str, *, value: float) -> Evidence:
    """The CV's total years: the model's own quote when it holds, otherwise the document's number.

    The model's quote needs **a** number (a stated range is an inference, T-024); the code search
    needs the **claimed** one. If the document states no such number at all, the claim is
    unsupported and the fixed evidence error stands — that is a document problem, not an item
    problem.
    """
    try:
        require_number(quote)
        return resolve_evidence(quote, pages, full_text)
    except EvidenceError:
        located = find_number_span(full_text, pages, value)
        if located is None:
            raise EvidenceError("The model cited evidence that is not in the document.") from None
        return located


# --- the line reference (T-068) ------------------------------------------------------------------
#
# The JD model names a line and never copies text. The prompt **prints the number** beside every
# document line (T-068 R1), so the model reads a number off instead of counting one; the
# `[[section: ...]]` annotations carry no number and are never document lines. The code maps the
# reference to the document's own line and finds the name there; a span is always a slice of
# `full_text`. The reference is a hint, not a citation: if the name is not on the line the model
# named (a stale number, a prompt-line count), the document is searched and the span still locates.

SECTION_LABEL_CONTENT = re.compile(r"^\[\[section: .*\]\]$")
LINE_NUMBER_PREFIX = re.compile(r"^\s*\d+ \| ?")


def document_line_map(labelled: str) -> list[int | None]:
    """Per line of the model's copy, the 0-based line in the document — `None` for a label line.

    `labelled_text` inserts one annotation line before each heading and redaction keeps every
    newline, so the model's copy has the document's lines plus the labels. The numbering is printed
    from this map, and a model that counts prompt lines instead of reading the printed number is
    mapped back through it (T-068).
    """
    mapping: list[int | None] = []
    document_line = 0
    for content in labelled.split("\n"):
        if SECTION_LABEL_CONTENT.match(content):
            mapping.append(None)
            continue
        mapping.append(document_line)
        document_line += 1
    return mapping


def numbered_text(text: str) -> tuple[str, list[int | None]]:
    """The document as the model reads it: every document line numbered, annotations not (T-068).

    The number is the line's own 1-based number in the document — the very value the model returns
    in `line` — so nothing has to be counted, and a number that was **read** cannot be off by one.
    The `[[section: ...]]` annotations keep their own line and carry no number, so they can never
    be returned as a document line. Returns the copy and the prompt-line → document-line map.
    """
    labelled = labelled_text(text)
    mapping = document_line_map(labelled)
    rendered: list[str] = []
    for content, document_line in zip(labelled.split("\n"), mapping, strict=True):
        if document_line is None:
            rendered.append(content)
            continue
        prefix = f"{document_line + 1:>4} |"
        rendered.append(f"{prefix} {content}" if content else prefix)
    return "\n".join(rendered), mapping


def strip_line_numbers(prompt: str) -> str:
    """The numbered prompt minus its numbers and annotation lines — byte-for-byte the document.

    The proof `strip_section_labels` gives for the labelled copy, for the numbered one (T-068 R1).
    """
    kept = [
        LINE_NUMBER_PREFIX.sub("", content)
        for content in prompt.split("\n")
        if not SECTION_LABEL_CONTENT.match(content)
    ]
    return "\n".join(kept)


def document_line_bounds(full_text: str, line: int) -> tuple[int, int] | None:
    """The `line`-th **0-based** line's offsets in `full_text`, or `None` past the end."""
    if line < 0:
        return None
    start = 0
    for _ in range(line):
        found = full_text.find("\n", start)
        if found == -1:
            return None
        start = found + 1
    end = full_text.find("\n", start)
    if end == -1:
        end = len(full_text)
    while end > start and full_text[end - 1].isspace():
        end -= 1
    return start, end


def line_candidates(line: int, mapping: Sequence[int | None] = ()) -> list[int]:
    """The document lines a 1-based reference may mean, most likely first — labels never included.

    The prompt prints each document line's own number, so the reference is read as a document line
    first. A model that counts prompt lines instead (the printed number is right there, but the
    fallback costs nothing) is mapped through `mapping`, and each reading also tolerates being off
    by one. An out-of-range reference yields no candidate, so the caller falls back to the document
    itself rather than guessing a line.
    """
    if line < 1:
        return []
    candidates: list[int] = []

    def add(value: int | None) -> None:
        if value is not None and value >= 0 and value not in candidates:
            candidates.append(value)

    direct = line - 1
    mapped = mapping[line - 1] if 1 <= line <= len(mapping) else None
    add(direct)
    add(mapped)
    for base in (direct, mapped):
        if base is None:
            continue
        add(base - 1)
        add(base + 1)
    return candidates


def locate_in_line(name: str, full_text: str, start: int, end: int) -> tuple[int, int] | None:
    """The name's span inside `[start, end)`, case-insensitively; `None` when it is not there.

    A **word-edge** match wins: a one-letter name ("R") must not be found inside "Required", so the
    first whole-term occurrence is preferred. A name the JD writes with a symbol ("C++") still
    matches at any edge. Only when no word-edge match exists does a plain substring decide — the
    model quoted what it read, and a name it read inside a longer word still locates rather than
    being dropped for the locator's taste.
    """
    needle = name.strip()
    if not needle:
        return None
    lowered_line = full_text[start:end].lower()
    lowered_name = needle.lower()
    fallback: tuple[int, int] | None = None
    index = lowered_line.find(lowered_name)
    while index != -1:
        absolute = start + index
        hit = (absolute, absolute + len(needle))
        if _edges_are_words(full_text, absolute, absolute + len(needle), needle):
            return hit
        if fallback is None:
            fallback = hit
        index = lowered_line.find(lowered_name, index + 1)
    return fallback


def resolve_line_evidence(
    name: str,
    line: int,
    mapping: Sequence[int | None],
    full_text: str,
    pages: list[Page],
    *,
    number: float | None = None,
) -> Evidence:
    """The name's span from a line reference: the named line first, then the document (T-068).

    With `number`, the evidence is the **line** that states the number (the claim and its number
    sit on one line: "3+ years of Python"), and a line that does not state it is not evidence.
    Without a number, the evidence is the name's own span. A name the document never writes raises
    `EvidenceError`, so the item is excluded and named exactly as a bad quote was.
    """
    for document_line in line_candidates(line, mapping):
        bounds = document_line_bounds(full_text, document_line)
        if bounds is None:
            continue
        hit = locate_in_line(name, full_text, *bounds)
        if hit is None:
            continue
        if number is None:
            return _evidence(*hit, pages)
        try:
            require_number(full_text[bounds[0] : bounds[1]], number)
        except EvidenceError:
            continue
        return _evidence(*bounds, pages)

    evidence = resolve_evidence(name, pages, full_text)
    if number is None:
        return evidence
    bounds = _line_bounds(full_text, evidence.char_start)
    require_number(full_text[bounds[0] : bounds[1]], number)
    return _evidence(*bounds, pages)


def resolve_line_number(
    value: float, line: int, mapping: Sequence[int | None], full_text: str, pages: list[Page]
) -> Evidence:
    """The line that states an overall minimum: the named line first, then the document's own.

    This is `resolve_min_years` for a line reference: the number must be on the line the model
    named, or on a candidate next to it, or in the document's own number spans (`T-050`). No number
    anywhere means no evidence, and the caller excludes the claim.
    """
    for document_line in line_candidates(line, mapping):
        bounds = document_line_bounds(full_text, document_line)
        if bounds is None:
            continue
        try:
            require_number(full_text[bounds[0] : bounds[1]], value)
        except EvidenceError:
            continue
        return _evidence(*bounds, pages)

    located = find_number_span(full_text, pages, value)
    if located is None:
        raise EvidenceError("The model cited evidence that is not in the document.")
    return located


async def record_model_call(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    step: str,
    role: Role,
    model_name: str,
    input_tokens: int,
    output_tokens: int,
    started: float,
    ok: bool,
    error: str | None,
) -> None:
    await record_llm_call(
        db,
        job_id=job_id,
        task_id=task_id,
        step=step,
        role=row_role(role),
        provider=provider_for(role),
        model=model_name,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=estimate_cost(role, input_tokens, output_tokens),
        latency_ms=int((perf_counter() - started) * 1000),
        ok=ok,
        error=error,
    )
