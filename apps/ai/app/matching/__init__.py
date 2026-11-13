"""Skill matching: catalogue canonicalisation + the match table. Code, not a model (AD-007b)."""

from app.matching.canonicalise import (
    CanonicalHit,
    Canonicaliser,
    CatalogueError,
    load_canonicaliser,
)
from app.matching.matcher import MatchError, build_match_table, write_match_table
from app.matching.models import (
    ExcessSkill,
    MatchTable,
    RequirementRow,
    UnmappedText,
)

__all__ = [
    "CanonicalHit",
    "Canonicaliser",
    "CatalogueError",
    "ExcessSkill",
    "MatchError",
    "MatchTable",
    "RequirementRow",
    "UnmappedText",
    "build_match_table",
    "load_canonicaliser",
    "write_match_table",
]
