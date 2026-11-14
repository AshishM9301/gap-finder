"""The score's weights and band thresholds — one versioned file, one source of truth.

`docs/PLAN.md` §5 is the contract; this file is its transcription. A change here is a visible diff
with a new `VERSION`, not a silent re-scoring of every past report. The test suite parses the
formula out of the doc and refuses a drift.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScoringConfig:
    """Weights (they sum to 1.0) and the two band thresholds, plus the version that names them."""

    version: str
    required_coverage: float
    nice_to_have: float
    experience_fit: float
    cert_gate: float
    strong_score: float
    moderate_score: float

    @property
    def weight_total(self) -> float:
        return self.required_coverage + self.nice_to_have + self.experience_fit + self.cert_gate


#: `PLAN.md` §5, verbatim: 0.55, 0.15, 0.20, 0.10; strong at 75, moderate at 45.
SCORING = ScoringConfig(
    version="score-v1",
    required_coverage=0.55,
    nice_to_have=0.15,
    experience_fit=0.20,
    cert_gate=0.10,
    strong_score=75.0,
    moderate_score=45.0,
)
