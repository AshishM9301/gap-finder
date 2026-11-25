"""Free text → a canonical catalogue skill, without a model and without a vector.

Three steps, in this order and no others:

1. **exact** — the text is the canonical name (`postgresql`);
2. **alias** — the text is one of the catalogue's aliases (`psql` → `postgresql`), and the alias
   that did it is recorded so the row can say *why*;
3. **normalised** — case, punctuation and a trailing version are folded away
   (`PostgreSQL 16` → `postgresql`).

A text that misses all three is `None`. It is never guessed into a skill: an unmapped requirement is
a question, not a gap.

**Two artefacts, two jobs (T-078).** A scan item carries the document's own slice as `term` and the
catalogue's resolvable label as `canonical`/`name`. `profile_from_scan` therefore names a skill by
its **canonical** (`rest-api`), never by the human display name (`REST APIs`), because the matcher
must be able to resolve every profile skill; the `term` and the evidence span still hold the words
the document actually used, so the report can show them. For a certification written only as its
acronym (`CKA`), `name` is the catalogue's **display label** (`Certified Kubernetes Administrator
(CKA)`) and `term` is the document's own slice (`CKA`). The chain's `require_in_quote(name, quote)`
rule applies to **chain-produced** claims, whose name is a quote from the document; it does **not**
apply to scan fixtures, whose name is a catalogue label and whose citation is the evidence span.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.certs import cert_key
from app.catalog.models import SkillCatalog
from app.matching.models import ScannedCertification, ScannedSkill, ScannedYears, ScanResult
from app.schemas.profile import (
    CandidateProfile,
    Certification,
    Evidence,
    Skill,
    YearsOfExperience,
)

MatchKind = Literal["exact", "alias", "normalised"]

_SPACES = re.compile(r"\s+")
#: A trailing version is separated from the name by **a space or a hyphen**. The hyphen matters
#: because the catalogue's canonical names are hyphenated (`owasp-top-10`) while people write them
#: with spaces ("OWASP Top 10"); both spellings must fold to the same key (T-043b).
_TRAILING_VERSION = re.compile(r"[\s-]+v?\d+(?:\.\d+)*$")
_PUNCTUATION = (".", "-", "_", "/", "\\", ",", ":", ";", "(", ")", "[", "]", "{", "}")


class CatalogueError(RuntimeError):
    """The catalogue contradicts itself. A data bug, never a user error."""


@dataclass(frozen=True)
class CanonicalHit:
    skill: str
    display_name: str
    matched_by: MatchKind
    alias: str | None = None


def normalise(text: str) -> str:
    """Lowercase, fold conjunctions and punctuation, collapse whitespace."""
    lowered = text.strip().lower().replace("&", " and ")
    for mark in _PUNCTUATION:
        lowered = lowered.replace(mark, " ")
    return _SPACES.sub(" ", lowered).strip()


def fold_version(text: str) -> str:
    """`postgresql 16` → `postgresql`, `python 3.11` → `python`, `owasp-top-10` → `owasp-top`.

    Narrow on purpose: the version must be a **separate trailing token**, so `s3`, `ec2`, `k8s`,
    `oauth2` and `c++` are never mistaken for a name plus a version.

    The separator may be a space **or a hyphen** (T-043b). The catalogue's canonical names are
    hyphenated, so without this `owasp-top-10` keyed as `owasp top 10` while its spaced spelling
    keyed as `owasp top` — the same skill, two keys, one of them unreachable. A canonical whose
    real last token is a number (`route-53`) loses it too; its own key and its aliases still meet,
    and a catalogue that ever gave two skills the same folded key is refused with `CatalogueError`.
    """
    return _TRAILING_VERSION.sub("", text).strip()


def _key(text: str) -> str:
    """Fold a trailing version from the **raw** text, then normalise what is left.

    The order is the whole point: `normalise()` flattens punctuation, so running the version fold
    after it would turn `python 3.11` into `python 3 11` and strip only the `11`, leaving a stray
    `3`. Folding first keeps `3.11` as one token and removes it whole — which is also how the
    catalogue's own `python 3` alias folds, so the two meet on the same key.

    The fold accepts a hyphen before the number as well as a space, so a hyphenated canonical and
    its spaced spelling (`owasp-top-10` / "OWASP Top 10") land on one key instead of two.
    """
    return normalise(fold_version(text))


def search_key(text: str) -> str:
    """The normalised key the resolver compares on, for code that must search by the same rule.

    The matcher searches a requirement's own wording against a profile's skill names (T-065) and it
    must fold exactly the way the catalogue does, or `K8s` and `k8s` are two keys again.
    """
    return _key(text)


class Canonicaliser:
    """An immutable index over catalogue rows.

    Build it from `build_catalog()` rows (or any mapping with `skill`, `display_name`, `aliases`).
    Rows are processed in sorted skill order, so the index — and every lookup — is deterministic.
    """

    def __init__(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self._canonical: dict[str, tuple[str, str]] = {}
        self._alias_exact: dict[str, tuple[str, str, str]] = {}
        self._alias_folded: dict[str, tuple[str, str, str]] = {}

        ordered = sorted(rows, key=lambda row: str(row["skill"]))
        for row in ordered:
            skill = str(row["skill"])
            display = str(row["display_name"])
            if skill in self._canonical:
                raise CatalogueError(f"duplicate canonical skill: {skill}")
            self._canonical[skill] = (skill, display)

            for alias in row.get("aliases") or []:
                text = str(alias)
                exact = text.strip().lower()
                if exact in self._alias_exact:
                    owner = self._alias_exact[exact][0]
                    if owner != skill:
                        raise CatalogueError(f"alias '{text}' is claimed twice")
                self._alias_exact[exact] = (skill, display, text)

                folded = _key(text)
                if folded and folded not in self._alias_folded:
                    self._alias_folded[folded] = (skill, display, text)
                elif folded and self._alias_folded[folded][0] != skill:
                    raise CatalogueError(f"alias '{text}' folds onto another skill's alias")

        self._canonical_by_key: dict[str, tuple[str, str]] = {}
        for skill, display in self._canonical.values():
            key = _key(skill)
            if key in self._canonical_by_key:
                raise CatalogueError(f"canonical names collide after normalisation: {skill}")
            self._canonical_by_key[key] = (skill, display)

        for alias, (skill, _, text) in self._alias_exact.items():
            owner = self._canonical.get(alias)
            if owner is not None and owner[0] != skill:
                raise CatalogueError(f"alias '{text}' shadows the skill {alias}")

        for key, (skill, _, text) in self._alias_folded.items():
            owner = self._canonical_by_key.get(key)
            if owner is not None and owner[0] != skill:
                raise CatalogueError(f"alias '{text}' shadows the skill {owner[0]}")

        self.row_count = len(self._canonical)
        #: The longest catalogue term, in tokens. The scan reads at most this many words at a step
        #: (T-064), so a four-word skill ("identity and access management") is still one match.
        self.max_term_tokens = max(
            (len(_tokens(term)) for term in (*self._canonical, *self._alias_exact)),
            default=1,
        )

    def canonicalise(self, text: str) -> CanonicalHit | None:
        cleaned = text.strip()
        if not cleaned:
            return None

        exact = cleaned.lower()
        if exact in self._canonical:
            skill, display = self._canonical[exact]
            return CanonicalHit(skill, display, "exact")

        if exact in self._alias_exact:
            skill, display, alias = self._alias_exact[exact]
            return CanonicalHit(skill, display, "alias", alias)

        key = _key(cleaned)
        if not key:
            return None
        if key in self._canonical_by_key:
            skill, display = self._canonical_by_key[key]
            return CanonicalHit(skill, display, "normalised")
        if key in self._alias_folded:
            skill, display, alias = self._alias_folded[key]
            return CanonicalHit(skill, display, "normalised", alias)
        return None


async def load_canonicaliser(db: AsyncSession) -> Canonicaliser:
    """Read the catalogue from the AI-owned table (T-030). Read-only; no model call."""
    rows = await db.execute(
        select(
            SkillCatalog.skill,
            SkillCatalog.display_name,
            SkillCatalog.aliases,
        ).order_by(SkillCatalog.skill)
    )
    return Canonicaliser(
        [
            {"skill": skill, "display_name": display, "aliases": aliases}
            for skill, display, aliases in rows
        ]
    )


# --- the deterministic scan (T-064) -------------------------------------------------------------
#
# The scan is the discovery step the quest replaces the extraction model with: the catalogue and a
# document, in, and a profile-shaped result with a span for every item, out. It **adds** a
# capability; it does not rewire the pipeline (that is a later task).
#
# Three properties are load-bearing and each has its own test:
#   * **exact spans** — an item's `term` is `text[char_start:char_end]`, character for character;
#   * **determinism** — document order, sorted catalogue order, no sets on the output path, so two
#     runs over one document produce the same bytes;
#   * **no invention** — a term is only an item when the canonicaliser resolved it, and a term that
#     is not in the document cannot be an item at all.

#: A word as a document writes it: letters/digits plus the characters a technology name carries
#: (`c++`, `c#`, `node.js`, `3.11`). Matching is therefore word-safe: `s3` is not found inside
#: `s3bucket`, and `go` is not found inside `going`, because neither is a token.
_TOKEN = re.compile(r"[A-Za-z0-9+#]+(?:\.[A-Za-z0-9+#]+)*")


@dataclass(frozen=True)
class _Token:
    text: str
    start: int
    end: int


class _PageLike(Protocol):
    """What the scan needs from `app.chains.support.Page` — no import from the chain layer."""

    start: int
    end: int
    source: str
    number: int | None


class ScanError(RuntimeError):
    """The scan cannot answer. The message is static and never contains the document's text."""


def _tokens(text: str) -> list[_Token]:
    return [_Token(match.group(0), match.start(), match.end()) for match in _TOKEN.finditer(text)]


def _evidence_at(
    pages: Sequence[_PageLike], start: int, end: int, artifact: str = "document"
) -> Evidence:
    page = next(
        (candidate for candidate in pages if candidate.start <= start < candidate.end), None
    )
    if page is not None:
        return Evidence(
            artifact=page.source,
            span=f"chars {start}-{end}",
            char_start=start,
            char_end=end,
            page=page.number,
        )
    return Evidence(
        artifact=pages[0].source if pages else artifact,
        span=f"chars {start}-{end}",
        char_start=start,
        char_end=end,
        page=None,
    )


def _close_brackets(text: str, start: int, end: int) -> int:
    """Never end a span inside a bracketed group the span itself opened: `(CKA)`, not `(CKA`."""
    span = text[start:end]
    for opening, closing in (("(", ")"), ("[", "]")):
        if span.count(opening) > span.count(closing) and text[end : end + 1] == closing:
            end += 1
    return end


def _scan_skills(
    text: str,
    canonicaliser: Canonicaliser,
    pages: Sequence[_PageLike],
    *,
    suppressed: Sequence[tuple[int, int, str]] = (),
) -> list[ScannedSkill]:
    """Every catalogue skill the document evidences, in document order, first span per skill.

    At each word the scan tries the **longest** catalogue phrase first ("identity and access
    management" before "access"), resolves it through the canonicaliser — never around it, so the
    alias table and the version fold do the work — and keeps the match. A skill listed twice is one
    skill with the first span, which is the rule the matcher already relies on.

    `suppressed` carries `(start, end, skill)` for a phrase that is **a certification's issuer
    written inside the certification's own name** ("AWS" in "AWS Certified Machine Learning -
    Specialty"): it names a credential, so it is not a skill requirement (T-076). The skip happens
    **here**, not after the scan, so a separate mention elsewhere in the document is still found —
    the document may ask for the technology as well as the certification.
    """
    tokens = _tokens(text)
    found: dict[str, ScannedSkill] = {}
    index = 0
    while index < len(tokens):
        limit = min(canonicaliser.max_term_tokens, len(tokens) - index)
        hit: CanonicalHit | None = None
        size = 0
        for candidate_size in range(limit, 0, -1):
            candidate = " ".join(token.text for token in tokens[index : index + candidate_size])
            hit = canonicaliser.canonicalise(candidate)
            if hit is not None:
                size = candidate_size
                break
        if hit is None:
            index += 1
            continue
        start = tokens[index].start
        end = tokens[index + size - 1].end
        if any(
            hit.skill == cert_skill and start >= cert_start and end <= cert_end
            for cert_start, cert_end, cert_skill in suppressed
        ):
            # The certification's own name, not a requirement: keep scanning, so the technology
            # named elsewhere in the document still counts (T-076).
            index += 1
            continue
        if hit.skill not in found:
            end = _close_brackets(text, start, end)
            found[hit.skill] = ScannedSkill(
                canonical=hit.skill,
                display_name=hit.display_name,
                matched_by=hit.matched_by,
                alias=hit.alias,
                term=text[start:end],
                evidence=_evidence_at(pages, start, end),
            )
        index += size
    return list(found.values())


#: A parenthetical in a certification name: `(CKA)`, `(AI-102)`, `(PMI-ACP)`.
_PARENTHETICAL = re.compile(r"\(([^)]*)\)")
#: A short code, not a sentence: the acronym or exam code a certificate is usually written as.
_CODE_LIKE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#./ -]{1,14}")


def _looks_like_a_code(text: str) -> bool:
    cleaned = text.strip()
    if not cleaned or not _CODE_LIKE.fullmatch(cleaned):
        return False
    return any(character.isupper() or character.isdigit() for character in cleaned)


def _certificate_phrases(
    certificates: Sequence[Mapping[str, Any]], canonicaliser: Canonicaliser
) -> dict[tuple[str, ...], Mapping[str, Any]]:
    """The word sequences that name a catalogue certification, longest-first at match time.

    A certificate is written several ways in a CV: the full name, the name without its trailing
    `(ACRONYM)`, or the acronym alone. All three are terms. A phrase that is also a **skill** is not
    a certification phrase: "GitHub Actions" is both in the catalogue, and a CV mentioning it
    evidences the skill, not a credential. A phrase two certificates claim is dropped — an
    ambiguous name is not a claim.
    """
    phrases: dict[tuple[str, ...], Mapping[str, Any]] = {}
    ambiguous: set[tuple[str, ...]] = set()

    for cert in sorted(certificates, key=lambda item: str(item.get("name") or "")):
        name = str(cert.get("name") or "").strip()
        if not name:
            continue
        variants = [name, _PARENTHETICAL.sub(" ", name)]
        variants.extend(
            inner for inner in _PARENTHETICAL.findall(name) if _looks_like_a_code(inner)
        )
        seen: set[tuple[str, ...]] = set()
        for variant in variants:
            key = tuple(token.text.lower() for token in _tokens(variant))
            if not key or key in seen:
                continue
            seen.add(key)
            if canonicaliser.canonicalise(" ".join(key)) is not None:
                continue
            if key in ambiguous:
                continue
            owner = phrases.get(key)
            if owner is not None and str(owner.get("name") or "") != name:
                ambiguous.add(key)
                phrases.pop(key, None)
                continue
            phrases[key] = cert
    return phrases


#: The words a CV puts **before** the year in a certification's date: a month, or the verb that says
#: the year is when it was issued. `(2024)` has no label at all. A phrase that says the opposite
#: ("valid until 2024", "expires 2027") is deliberately **not** here: an expiry is not an
#: acquisition, and carrying it would make a stale certification look current (T-075).
#:
#: **One list, both forms.** The parenthetical form and the phrase form read the same words, so a
#: wording one of them understands cannot be a blind spot in the other (`certified in 2024` is the
#: project's own vocabulary — `tests/evaluation/test_checks.py`). Adding an expiry word here would
#: open the hole the note above closes, so it is not a list to grow carelessly.
_ACQUISITION = (
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
    r"|issued|obtained|earned|acquired|certified|completed|since|in|on|as\s+of)"
)
_DATE_LABEL = rf"{_ACQUISITION}\s*:?\s*"

#: The date a document states **next to** a certification name, in the forms a CV writes it
#: (T-075): `(2024)` / `(Issued 2024)` / `(Jan 2024)`, `in 2019` / `since 2019` / `issued 2019` /
#: `certified in 2024`, `- 2023` (a hyphen, an en dash or an em dash — the bullet-list form), and
#: `..., 2023`. Exactly one four-digit year each.
#:
#: **Not taken, on purpose**: `| 2023`, `Awarded 2023`, `awarded in 2023` and `received in 2023`.
#: They fail conservatively (the certification keeps its name-only span and `freshness` fails), so
#: they are a limitation, not a false pass — a separate task if a document ever needs them.
_CERT_PARENTHETICAL_DATE = re.compile(
    rf"\s*\(\s*(?:{_DATE_LABEL})?(?:19|20)\d{{2}}\s*\)", re.IGNORECASE
)
_CERT_PHRASE_DATE = re.compile(
    rf"\s*,?\s+{_ACQUISITION}\s*:?\s*(?:in\s+)?(?:19|20)\d{{2}}\b",
    re.IGNORECASE,
)
#: `- 2023`, `– 2023`, `— 2023`. The dash must sit next to the name and be followed by the year and
#: nothing else: "… Associate - a course" is not a date.
_CERT_DASH_DATE = re.compile(r"\s*[-–—]\s*(?:19|20)\d{2}\b")
_CERT_COMMA_DATE = re.compile(r"\s*,\s*(?:19|20)\d{2}\b")


def _certificate_date_end(text: str, end: int) -> int:
    """Extend a certification's span over the date the document states next to it (T-075).

    The evidence is what the `freshness` check reads and what the report's *"Why?"* shows, so a span
    that stops at the name cannot be checked — by the code or by a reader — and **every** held
    certification is reported as unprovable.

    Narrow on purpose: a single four-digit year, immediately after the name, in one of the four
    forms above. A parenthetical that carries a **range** (`(2024 - 2027)`) or an expiry
    (`(expires 2027)`) is left alone, because the check reads the last year and would take the
    expiry for the acquisition date; a bare year with no bracket, comma or dash is not consumed; a
    dash followed by words is not a date; and a full stop ends the search.
    """
    for pattern in (
        _CERT_PARENTHETICAL_DATE,
        _CERT_DASH_DATE,
        _CERT_PHRASE_DATE,
        _CERT_COMMA_DATE,
    ):
        match = pattern.match(text, end)
        if match is not None:
            return match.end()
    return end


def _scan_certifications(
    text: str,
    pages: Sequence[_PageLike],
    certificates: Sequence[Mapping[str, Any]],
    canonicaliser: Canonicaliser,
) -> list[ScannedCertification]:
    """Every catalogue certification the document names, in document order, first span each.

    The span is the name **and the date the document states next to it** when there is one (T-075),
    so `freshness` can see the year and the report can show it.
    """
    phrases = _certificate_phrases(certificates, canonicaliser)
    longest = max((len(key) for key in phrases), default=0)
    tokens = _tokens(text)
    found: dict[str, ScannedCertification] = {}
    index = 0
    while index < len(tokens):
        size = min(longest, len(tokens) - index)
        matched = 0
        while size > 0:
            key = tuple(token.text.lower() for token in tokens[index : index + size])
            cert = phrases.get(key)
            if cert is not None:
                name = str(cert.get("name") or "")
                if name and name not in found:
                    start = tokens[index].start
                    end = _close_brackets(text, start, tokens[index + size - 1].end)
                    end = _certificate_date_end(text, end)
                    # The date may sit **inside** the certification's own bracket
                    # (`… Associate (AZ-104, 2023)`), so close what the span opened *after* the
                    # extension — a span that stops at `2023` is unbalanced and the report shows it
                    # that way (T-075 rework).
                    end = _close_brackets(text, start, end)
                    found[name] = ScannedCertification(
                        name=name,
                        issuer=cert.get("issuer"),
                        term=text[start:end],
                        evidence=_evidence_at(pages, start, end),
                    )
                matched = size
                break
            size -= 1
        index += matched or 1
    return list(found.values())


#: A years statement: the number, an optional `+`/`plus`, then the unit. The number may be a digit
#: (`10`), a word (`eight`) or two words (`twenty three` / `twenty-three`).
_YEARS_STATEMENT = re.compile(
    r"(?<![A-Za-z0-9])(?P<number>\d{1,3}|[A-Za-z]+(?:[-\s][A-Za-z]+)?)"
    r"\s*(?:\+|plus)?\s*(?:years?|yrs?)(?![A-Za-z])",
    re.IGNORECASE,
)


def _number_words() -> dict[str, float]:
    """Every word a number up to 100 can be written as → its value (T-050's `number_forms`)."""
    from app.chains.support import number_forms

    mapping: dict[str, float] = {}
    for value in range(0, 101):
        for form in number_forms(float(value)):
            mapping.setdefault(form, float(value))
            mapping.setdefault(form.replace("-", " "), float(value))
    return mapping


def _number_value(written: str, words: Mapping[str, float]) -> tuple[float, int] | None:
    """The value of a written number, and the offset in `written` where the number starts.

    The statement's pattern may swallow a word of prose before the number ("with three years"),
    because a number can be two words ("twenty three"). Only the last one or two words are the
    number; the rest is context, and the span must not include it.
    """
    if written.isdigit():
        return float(int(written)), 0
    spaced = written.replace("-", " ")
    parts = spaced.split()
    for size in (2, 1):
        if size > len(parts):
            continue
        candidate = " ".join(parts[-size:])
        value = words.get(candidate)
        if value is not None:
            # `-` → " " keeps the length, so the offset is valid in the original slice.
            return value, spaced.rfind(candidate)
    return None


def _issuer_suppressions(
    certifications: Sequence[ScannedCertification], canonicaliser: Canonicaliser
) -> list[tuple[int, int, str]]:
    """The `(start, end, skill)` spans whose skill is a certification's **issuer** (T-076).

    A credential's name may begin with the body that issues it — "AWS Certified Machine Learning -
    Specialty" — and the catalogue knows that body ("Amazon Web Services"). The scan then reads
    "AWS" as a skill requirement, which nothing in a CV has to match: a **false gap** for a skill
    the JD never asked for, and the score falls for it.

    Narrow on purpose: only a skill whose canonical **is** the issuer's canonical, inside that
    certification's own span. A technology written **beside** the certification is untouched, and a
    technology inside a name whose issuer is not a skill is untouched too — "Kubernetes" in
    "Certified Kubernetes Administrator (CKA)" is a real skill, and dropping it would make a CKA
    holder look like a gap (the dataset's pair-19 is exactly that CV).
    """
    found: list[tuple[int, int, str]] = []
    for cert in certifications:
        if not cert.issuer:
            continue
        hit = canonicaliser.canonicalise(cert.issuer)
        if hit is None:
            continue
        found.append((cert.evidence.char_start, cert.evidence.char_end, hit.skill))
    return found


#: A certification the catalogue cannot name, written in a **requirement list**. A credential is a
#: **name**, not a sentence: the phrase must contain a proper-name word besides `Certified` /
#: `Certification` / `Certificate` / `Credential`, and determiners and pronouns are never part of it
#: ("This certificate", "Our Certificate", "Her certification" are prose, not credentials — T-077).
#: Horizontal whitespace only: a line break must not glue the previous sentence's last word on.
_WORDING_LEAD = frozenset(
    word.casefold()
    for word in (
        "Required Preferred Nice Must Should Ideally Have Holds An A The This These That Those "
        "Our Her His Its Their My Your Some Any Each Every All Other Both Such What Which Who Whose"
    ).split()
)
_CREDENTIAL_WORDS = frozenset(("certified", "certification", "certificate", "credential"))
_NAME_TOKEN = re.compile(r"[A-Za-z0-9+#./-]+")
_CERT_WORDING = re.compile(
    r"\b(?P<name>"
    r"(?:(?!(?:Required|Preferred|Nice|Must|Should|Ideally|Have|Holds|An|A|The|This|These|"
    r"That|Those|Our|Her|His|Its|Their|My|Your|Some|Any|Each|Every|All|Other|Both|Such|"
    r"What|Which|Who|Whose)\b)[A-Z][A-Za-z0-9+#./]*[ \t]+)*"
    r"(?:[Cc]ertified|[Cc]ertification|[Cc]ertificate|[Cc]redential)"
    r"(?:[ \t]+(?:[A-Z][A-Za-z0-9+#./]*|[-–][ \t]*[A-Z][A-Za-z0-9+#./]*))*"
    r"(?:[ \t]*\([A-Za-z0-9+#./ -]+\))?"
    r")"
)


def _catalogue_names_cert(key: str, known: Sequence[str]) -> bool:
    """The phrase, or its singular when it is plural, names a catalogue credential (T-077)."""
    forms = (key, key[:-1]) if key.endswith("s") else (key,)
    return any(
        form in known or any(entry.startswith(form) or form.startswith(entry) for entry in known)
        for form in forms
    )


def _scan_wording_certifications(
    text: str, pages: Sequence[_PageLike], certificates: Sequence[Mapping[str, Any]]
) -> list[ScannedCertification]:
    """Credential-looking phrases the **catalogue cannot name**, in document order (T-077).

    A requirement the catalogue cannot name must not vanish: the gate would read "met" about a
    credential nobody checked. The phrase is the JD's own wording, and its span is the document's
    slice, so the report can show it and the user can see the question. It must be a **name**: a
    proper-name word besides the credential word, and not a prose phrase or a plural of a catalogue
    credential (both would invent a false requirement and cost the candidate a band).
    """
    known = [cert_key(str(cert.get("name") or "")) for cert in certificates]
    found: dict[str, ScannedCertification] = {}
    taken: list[tuple[int, int]] = []
    for match in _CERT_WORDING.finditer(text):
        name = match.group("name").rstrip(". ,:")
        if not name or name[0].islower():
            continue
        proper = [
            token
            for token in _NAME_TOKEN.findall(name)
            if token[:1].isupper()
            and token.casefold() not in _CREDENTIAL_WORDS
            and token.casefold() not in _WORDING_LEAD
        ]
        if not proper:
            continue  # A credential word in a sentence is not a credential's name.
        key = cert_key(name)
        if _catalogue_names_cert(key, known):
            continue  # The catalogue names this one — the ordinary scan already carries it.
        if key in found:
            continue
        end = match.end() - (len(match.group("name")) - len(name))
        start = match.start()
        if any(start < other_end and end > other_start for other_start, other_end in taken):
            continue  # A shorter phrase inside a credential already taken is not another one.
        taken.append((start, end))
        found[key] = ScannedCertification(
            name=name,
            issuer=None,
            term=text[start:end],
            evidence=_evidence_at(pages, start, end),
        )
    return list(found.values())


def _scan_years(text: str, pages: Sequence[_PageLike]) -> ScannedYears | None:
    """The document's stated total experience, and the phrase that states it.

    The **largest** statement is the total: "3 years with Python" and "8 years of experience" on
    the same CV describe 8 years of work, not 3. Ties go to the first occurrence, so the result is
    deterministic. A document that states no number next to "year(s)" states no total.
    """
    words = _number_words()
    best: tuple[float, int, int] | None = None
    for match in _YEARS_STATEMENT.finditer(text):
        number = match.group("number")
        trimmed = number.strip().lower()
        resolved = _number_value(trimmed, words)
        if resolved is None:
            continue
        value, offset = resolved
        start = match.start("number") + (len(number) - len(number.lstrip())) + offset
        if best is None or value > best[0]:
            best = (value, start, match.end())
    if best is None:
        return None
    value, start, end = best
    return ScannedYears(value=value, term=text[start:end], evidence=_evidence_at(pages, start, end))


def scan_document(
    text: str,
    canonicaliser: Canonicaliser,
    *,
    pages: Sequence[_PageLike] = (),
    certificates: Sequence[Mapping[str, Any]] = (),
    suppress_issuer_skills: bool = False,
) -> ScanResult:
    """Read a document with the catalogue: skills, certifications, years and the role level.

    `text` is the **verbatim** document — the same string the quote locator searches and the one
    `pages` index into, never the labelled copy the model reads (T-062). `certificates` is the
    catalogue's certification vocabulary (`app.analysis.certs.catalogue_cert_terms`).

    `suppress_issuer_skills` is the **caller's** decision, because the scan cannot tell a job
    description from a resume and the two sides are not the same (T-076): on the **requirement**
    side the vendor inside a certification's name is part of the credential's name, not a skill the
    document asks for, so it is set aside; on the **profile** side that same vendor is **evidence
    the candidate uses the technology** — holding the AWS Solutions Architect certification *is*
    AWS experience — so the default keeps it. The caller reading a **requirement list** passes
    `True`; nothing else changes.

    That same requirement-side flag also carries a credential the catalogue **cannot name** as a
    wording certification (T-077): a JD's requirement must never vanish and make the gate read
    "met" for a credential nobody checked. The profile side never emits one, so an unverifiable
    credential can never be counted as held.

    No model, no vector, no randomness: the same document and catalogue produce the same bytes.
    """
    from app.analysis.seniority import level_span

    level = level_span(text)
    certifications = _scan_certifications(text, pages, certificates, canonicaliser)
    if suppress_issuer_skills:
        # Only a requirement list carries an unnameable credential: the profile side must never
        # produce a "held" claim we cannot check (T-077).
        known = [cert_key(cert.name) for cert in certifications]
        taken = [(cert.evidence.char_start, cert.evidence.char_end) for cert in certifications]
        for wording in _scan_wording_certifications(text, pages, certificates):
            key = cert_key(wording.name)
            if key in known or any(
                entry.startswith(key) or key.startswith(entry) for entry in known
            ):
                continue
            span = (wording.evidence.char_start, wording.evidence.char_end)
            if any(span[0] < end and span[1] > start for start, end in taken):
                # A phrase inside a certification the catalogue already named is not a second one.
                continue
            known.append(key)
            taken.append(span)
            certifications.append(wording)
    return ScanResult(
        # The certifications come first: a skill that is a certification's own issuer is not a
        # requirement (T-076), and the rule needs the certification's span to say where "inside" is.
        skills=_scan_skills(
            text,
            canonicaliser,
            pages,
            suppressed=(
                _issuer_suppressions(certifications, canonicaliser)
                if suppress_issuer_skills
                else ()
            ),
        ),
        certifications=certifications,
        years=_scan_years(text, pages),
        level=level[2] if level is not None else None,
        level_term=text[level[0] : level[1]] if level is not None else None,
        level_evidence=_evidence_at(pages, level[0], level[1]) if level is not None else None,
        catalogue_rows=canonicaliser.row_count,
        certificate_rows=len({str(cert.get("name")) for cert in certificates}),
    )


def profile_from_scan(result: ScanResult) -> CandidateProfile:
    """The scan as the profile shape the rest of the product already consumes.

    The scan fills what a rule can prove: skills, certifications and years, each with its span.
    A skill is named by its **canonical** (`rest-api`), never by its display spelling (`REST APIs`):
    the matcher resolves the name, and a display spelling the catalogue cannot resolve would become
    a false gap and an unmapped question (T-078). The document's own words stay in the scan's `term`
    and in the evidence span, which is what the report shows. A certification's `name` is likewise a
    catalogue display label — an acronym-only mention (`CKA`) keeps that label while its evidence
    locates the document's own slice; the chain's name-in-quote rule is for chain quotes, not scan
    labels (see the module docstring).

    `roles` and `education` are left empty — a rule cannot tell an employer from a technology
    (T-066), and an invented role is as harmful as an invented skill. A document with no stated
    years has no profile: the caller must say so, not default to 0.

    The scan's `level` is **not** folded into a role either. The profile shape has no level field,
    and an empty `roles` list is the honest shape for it; a caller that scores this profile passes
    `result.level` to `seniority_delta(..., level=...)` so the word the document stated is used
    without a fabricated title. Without it, the candidate's level is an absent input and the scorer
    takes the conservative value (T-079).
    """
    if result.years is None:
        raise ScanError("The document states no years of experience.")
    return CandidateProfile(
        skills=[Skill(name=skill.canonical, evidence=skill.evidence) for skill in result.skills],
        years=YearsOfExperience(value=result.years.value, evidence=result.years.evidence),
        certifications=[
            Certification(name=cert.name, issuer=cert.issuer, evidence=cert.evidence)
            for cert in result.certifications
        ],
    )
