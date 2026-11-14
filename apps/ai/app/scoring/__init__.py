"""The score: computed from the factors, in code, reproducibly (AD-006)."""

from app.scoring.config import SCORING, ScoringConfig
from app.scoring.models import Band, CertificationCheck, ScoreFactors, ScoreResult
from app.scoring.scorer import band_for, recompute_score, score_match_table

__all__ = [
    "SCORING",
    "Band",
    "CertificationCheck",
    "ScoreFactors",
    "ScoreResult",
    "ScoringConfig",
    "band_for",
    "recompute_score",
    "score_match_table",
]
