"""The matcher: a candidate profile and a JD's requirements → a match table.

Deterministic code only — no model call, no embeddings (`AD-007b`). A requirement matches a profile
skill **only** when both canonicalise to the same catalogue skill; the row records which alias did
it, so every match is explainable.

**The JD is a vocabulary too (T-065).** A requirement the catalogue cannot resolve used to become
invisible — and, with the model no longer absorbing the alias table's gaps, a false gap: the user
told to learn a skill they already have. So *for that requirement only* the profile's skill names
are searched with **the JD's own wording** — the whole phrase first, then its long non-stopword
words, each only as a *whole* skill name. The wording cannot invent a skill: a profile skill is the
document's own text, and a substring never counts.

What is searched decides what absence means. A **single-word** requirement is a name, so its absence
is a gap, reported with its JD span. A **phrase** the catalogue cannot resolve stays `unmapped`:
with only the JD's words to search, a CV that phrases it differently is not evidence that the skill
is missing, so it is a question, not a gap.
"""

import uuid
from collections.abc import Sequence
from pathlib import Path

from app.matching.canonicalise import CanonicalHit, Canonicaliser, search_key
from app.matching.models import ExcessSkill, MatchTable, RequirementRow, UnmappedText
from app.schemas.profile import CandidateProfile, Skill
from app.schemas.requirements import Requirements, SkillRequirement
from app.services.artifacts import ArtifactWriter, WrittenArtifact


class MatchError(RuntimeError):
    """The match table violates its own invariant. Never user content in the message."""


# --- the JD's own wording (T-065) -----------------------------------------------------------------

#: Words that never name a skill on their own. A requirement is often written as a sentence
#: ("strong experience with distributed systems"): its whole phrase is still searched, but these
#: words are not search terms by themselves, so "with" or "years" cannot match a profile skill that
#: is that word.
_WORDING_STOPWORDS = frozenset(
    """
    about above after along also and any are bonus both but can could desirable do does essential
    experience familiar familiarity fluent for from good great has have having ideal in including
    into is it its knowledge like minimum more most must need nice of on or other our plus prefer
    preferred proficient required requirement requirements skill skills solid some strong than that
    the their them then there these they this those through to understanding using very want wants
    well what when where which while who will with work working would year years you your
    """.split()
)

#: The shortest word that may be a search term **on its own**. "C", "R" and "go" are catalogue
#: skills and English words; a longer word is a name. Short words match only as part of a phrase.
_WORDING_MIN_TOKEN = 4


def wording_search_terms(text: str) -> tuple[str, list[str]]:
    """A requirement's own wording as search terms: the whole phrase, then its usable words.

    The phrase is `search_key` — the same fold the catalogue uses — so `K8s`, `k8s` and `K8S.`
    agree. The words are the fallback and they are deliberately few: long enough to be a name, and
    not a word a sentence is built from.
    """
    phrase = search_key(text)
    if not phrase:
        return "", []
    return phrase, [
        token
        for token in phrase.split()
        if len(token) >= _WORDING_MIN_TOKEN and token not in _WORDING_STOPWORDS
    ]


def _wording_match(
    phrase: str, terms: list[str], profile_names: dict[str, Skill]
) -> tuple[Skill, str] | None:
    """The profile skill the JD's wording names, and the term that did it.

    The **whole phrase** is tried first. Each usable word is then tried **only against a profile
    skill whose whole name is that word**: "Racket programming" finds "Racket"; "Quantum Basket
    Weaving" does not find "Underwater Basket Weaving". A substring never counts.
    """
    skill = profile_names.get(phrase)
    if skill is not None:
        return skill, phrase
    for term in terms:
        skill = profile_names.get(term)
        if skill is not None:
            return skill, term
    return None


def _wording_canonical(phrase: str) -> str:
    """A stable, readable label for a requirement no catalogue row can name."""
    return phrase.replace(" ", "-")


def _profile_hits(
    profile: CandidateProfile, canonicaliser: Canonicaliser
) -> list[tuple[Skill, CanonicalHit | None]]:
    return [(skill, canonicaliser.canonicalise(skill.name)) for skill in profile.skills]


# --- one requirement, however many times the model listed it (T-074) -----------------------------


def requirement_key(name: str, canonicaliser: Canonicaliser) -> str:
    """A requirement's identity: its canonical skill, or its wording when unresolvable.

    "K8s" and "Kubernetes" are one requirement because the canonicaliser resolves both. A name the
    catalogue cannot place is identified by its own wording, so two *different* questions stay two
    questions — a de-duplication must never merge them (T-074).
    """
    hit = canonicaliser.canonicalise(name)
    return hit.skill if hit is not None else (search_key(name) or name.casefold())


def deduplicate_requirements(
    skills: Sequence[SkillRequirement], canonicaliser: Canonicaliser
) -> tuple[list[SkillRequirement], list[str]]:
    """One row per requirement: the **first** row wins, like the profile side (T-074).

    The repetition is named in the warnings rather than silently corrected, and the note tells the
    truth about what the JD wrote: one spelling repeated, or one requirement written two ways. The
    chain emits these warnings (they are the only route to the report); the matcher calls this too
    as a silent safety net, so a report built from a duplicated list has one row and one warning.
    """
    unique: list[SkillRequirement] = []
    counts: dict[str, int] = {}
    spellings: dict[str, list[str]] = {}
    keys: list[str] = []
    seen: set[str] = set()
    for item in skills:
        key = requirement_key(item.name, canonicaliser)
        counts[key] = counts.get(key, 0) + 1
        names = spellings.setdefault(key, [])
        if item.name not in names:
            names.append(item.name)
        if key in seen:
            continue
        seen.add(key)
        keys.append(key)
        unique.append(item)

    warnings: list[str] = []
    for item, key in zip(unique, keys, strict=True):
        count = counts[key]
        if count <= 1:
            continue
        names = spellings[key]
        if len(names) == 1:
            times = "twice" if count == 2 else f"{count} times"
            note = f"Listed {item.name!r} {times} in the job description; counted it once."
        else:
            forms = ", ".join(repr(name) for name in names)
            note = (
                f"Listed this requirement more than once in the job description, as {forms}; "
                "counted it once."
            )
        warnings.append(note)
    return unique, warnings


def build_match_table(
    *,
    profile: CandidateProfile,
    requirements: Requirements,
    canonicaliser: Canonicaliser,
) -> MatchTable:
    """Build the table. Input order is preserved, so the output is byte-for-byte repeatable."""
    # T-074: one requirement per canonical name. The chain de-duplicates **with** a warning (the
    # only route to the report); this pass is the silent safety net for a direct caller, so the row
    # list and the coverage check agree on the same unique list. No second warning is emitted here.
    skills, _ = deduplicate_requirements(requirements.skills, canonicaliser)
    requirements = requirements.model_copy(update={"skills": skills})

    hits = _profile_hits(profile, canonicaliser)
    by_canonical: dict[str, tuple[Skill, CanonicalHit]] = {}
    profile_names: dict[str, Skill] = {}
    unmapped: list[UnmappedText] = []

    for skill, hit in hits:
        name = search_key(skill.name)
        if name and name not in profile_names:
            # A skill listed twice is one name: keep the first evidence.
            profile_names[name] = skill
        if hit is None:
            unmapped.append(UnmappedText(side="profile", text=skill.name, evidence=skill.evidence))
        elif hit.skill not in by_canonical:
            by_canonical[hit.skill] = (skill, hit)

    matched: list[RequirementRow] = []
    missing: list[RequirementRow] = []
    wanted: set[str] = set()
    #: Profile names the JD's wording placed (T-065), so their `unmapped` entry is not a question
    #: any more — the same text must not be reported as both placed and unplaceable.
    placed: set[str] = set()

    for requirement in requirements.skills:
        hit = canonicaliser.canonicalise(requirement.name)
        if hit is None:
            phrase, terms = wording_search_terms(requirement.name)
            found = _wording_match(phrase, terms, profile_names) if phrase else None
            if found is not None:
                skill, term = found
                placed.add(search_key(skill.name))
                # A profile skill the catalogue does know is not excess just because the
                # requirement's own spelling missed it.
                profile_hit = canonicaliser.canonicalise(skill.name)
                if profile_hit is not None:
                    wanted.add(profile_hit.skill)
                matched.append(
                    RequirementRow(
                        requirement=requirement.name,
                        status="matched",
                        canonical=_wording_canonical(phrase),
                        display_name=requirement.name,
                        required=requirement.required,
                        min_years=requirement.min_years,
                        matched_by="wording",
                        alias=term,
                        jd_evidence=requirement.evidence,
                        profile_skill=skill.name,
                        profile_evidence=skill.evidence,
                        profile_matched_by="wording",
                        profile_alias=term,
                    )
                )
                continue
            if phrase and len(phrase.split()) == 1:
                # One word is a name: if the document does not name it, the skill is absent. A
                # phrase is a description, and absence of a description is not absence of a skill.
                missing.append(
                    RequirementRow(
                        requirement=requirement.name,
                        status="missing",
                        canonical=_wording_canonical(phrase),
                        display_name=requirement.name,
                        required=requirement.required,
                        min_years=requirement.min_years,
                        matched_by="wording",
                        jd_evidence=requirement.evidence,
                    )
                )
                continue
            unmapped.append(
                UnmappedText(
                    side="requirement",
                    text=requirement.name,
                    evidence=requirement.evidence,
                )
            )
            continue

        wanted.add(hit.skill)
        satisfied = by_canonical.get(hit.skill)
        row = RequirementRow(
            requirement=requirement.name,
            status="matched" if satisfied else "missing",
            canonical=hit.skill,
            display_name=hit.display_name,
            required=requirement.required,
            min_years=requirement.min_years,
            matched_by=hit.matched_by,
            alias=hit.alias,
            jd_evidence=requirement.evidence,
            profile_skill=satisfied[0].name if satisfied else None,
            profile_evidence=satisfied[0].evidence if satisfied else None,
            profile_matched_by=satisfied[1].matched_by if satisfied else None,
            profile_alias=satisfied[1].alias if satisfied else None,
        )
        (matched if satisfied else missing).append(row)

    if placed:
        unmapped = [
            row
            for row in unmapped
            if not (row.side == "profile" and search_key(row.text) in placed)
        ]

    excess: list[ExcessSkill] = []
    seen: set[str] = set()
    for skill, hit in hits:
        if hit is None or hit.skill in wanted or hit.skill in seen:
            continue
        seen.add(hit.skill)
        excess.append(
            ExcessSkill(
                skill=skill.name,
                canonical=hit.skill,
                display_name=hit.display_name,
                matched_by=hit.matched_by,
                alias=hit.alias,
                evidence=skill.evidence,
            )
        )

    table = MatchTable(
        matched=matched,
        missing=missing,
        unmapped=unmapped,
        excess=excess,
        catalogue_rows=canonicaliser.row_count,
    )
    _check_coverage(table, requirements)
    return table


def _check_coverage(table: MatchTable, requirements: Requirements) -> None:
    """Every requirement exactly once; no canonical in both matched and missing."""
    unmapped_requirements = [row for row in table.unmapped if row.side == "requirement"]
    if table.requirement_count != len(requirements.skills):
        raise MatchError("a requirement was dropped from the match table")
    if table.requirement_count != len(table.matched) + len(table.missing) + len(
        unmapped_requirements
    ):
        raise MatchError("the match table counts a requirement twice")

    matched = {row.canonical for row in table.matched}
    missing = {row.canonical for row in table.missing}
    if matched & missing:
        raise MatchError("a canonical skill is both matched and missing")


def write_match_table(
    *,
    data_dir: str | Path,
    job_id: uuid.UUID,
    attempt: int,
    table: MatchTable,
) -> WrittenArtifact:
    """Write the table once under `data/artifacts/{job_id}/`, with its sha256."""
    writer = ArtifactWriter(Path(data_dir) / "artifacts")
    return writer.write(
        job_id,
        kind="match-table",
        name="match-table",
        attempt=max(1, attempt),
        payload=table.model_dump(mode="json"),
    )
