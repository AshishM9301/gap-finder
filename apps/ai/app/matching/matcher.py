"""The matcher: a candidate profile and a JD's requirements → a match table.

Deterministic code only — no model call, no embeddings (`AD-007b`). A requirement matches a profile
skill **only** when both canonicalise to the same catalogue skill; the row records which alias did
it, so every match is explainable.
"""

import uuid
from pathlib import Path

from app.matching.canonicalise import CanonicalHit, Canonicaliser
from app.matching.models import ExcessSkill, MatchTable, RequirementRow, UnmappedText
from app.schemas.profile import CandidateProfile, Skill
from app.schemas.requirements import Requirements
from app.services.artifacts import ArtifactWriter, WrittenArtifact


class MatchError(RuntimeError):
    """The match table violates its own invariant. Never user content in the message."""


def _profile_hits(
    profile: CandidateProfile, canonicaliser: Canonicaliser
) -> list[tuple[Skill, CanonicalHit | None]]:
    return [(skill, canonicaliser.canonicalise(skill.name)) for skill in profile.skills]


def build_match_table(
    *,
    profile: CandidateProfile,
    requirements: Requirements,
    canonicaliser: Canonicaliser,
) -> MatchTable:
    """Build the table. Input order is preserved, so the output is byte-for-byte repeatable."""
    hits = _profile_hits(profile, canonicaliser)
    by_canonical: dict[str, tuple[Skill, CanonicalHit]] = {}
    unmapped: list[UnmappedText] = []

    for skill, hit in hits:
        if hit is None:
            unmapped.append(UnmappedText(side="profile", text=skill.name, evidence=skill.evidence))
        elif hit.skill not in by_canonical:
            # A skill listed twice in the CV is one skill: keep the first evidence.
            by_canonical[hit.skill] = (skill, hit)

    matched: list[RequirementRow] = []
    missing: list[RequirementRow] = []
    wanted: set[str] = set()

    for requirement in requirements.skills:
        hit = canonicaliser.canonicalise(requirement.name)
        if hit is None:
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
