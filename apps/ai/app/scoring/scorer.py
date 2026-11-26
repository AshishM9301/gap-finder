"""The score, in code. No model call, no randomness, no clock.

`PLAN.md` §5 (made total by `AD-011`):

    required_coverage = matched(required skills) / total(required skills)
    nice_to_have      = matched(nice-to-have skills) / total(nice-to-have skills)
    experience_delta  = clamp(years_required - years_evidence, -1, +1)
    seniority_delta   = -1 (over) | 0 (par) | +1 (under); None = the candidate's level was not read
    cert_gate         = 1.0 if every required cert is held else 0.0
    experience_fit    = clamp(1 - (max(0, experience_delta) + max(0, seniority_delta)) / 2, 0, 1)
    score = 100 * (0.55*required_coverage + 0.15*nice_to_have
                   + 0.20*experience_fit + 0.10*cert_gate)

Coverage counts **resolvable** requirements only: an `unmapped` requirement is a question about our
catalogue, not a gap for the candidate, so it is not in the denominator (T-031's fourth bucket). A
JD that lists the same required skill twice keeps two rows, so the denominator counts the JD's own
repetition.

**An absent seniority input is not a par.** `seniority_delta=None` means the profile stated no role
at all — the scan leaves `roles` empty by contract (T-064), and the model may fail to extract one.
The scorer resolves it to `+1` (under), the worst case, because a silent `0` would be
indistinguishable from "the candidate is at the same level" and would **raise** the score for a
candidate nobody judged (T-079). It is the seniority analogue of the years-unknown rule above; the
stored `ScoreFactors` carries the resolved value. A profile that does carry roles but states no
ladder word is not this case: its delta is 0 (T-064), and a JD with no level is 0 for everyone.

**But a JD whose requirements are all unresolvable is not a 100 % match.** If the JD named at least
one requirement and none of them could be resolved, the score is not computable — the 1.0 would be
an artefact of an empty denominator. `score_match_table` raises `ScoringError` in that case; a JD
that names no requirements at all still scores (the documented rule).
"""

import re
from collections.abc import Mapping, Sequence

from app.matching.models import MatchTable
from app.scoring.config import SCORING, ScoringConfig
from app.scoring.models import Band, CertificationCheck, ScoreFactors, ScoreResult

_CERT_NOISE = re.compile(r"[^a-z0-9]+")


class ScoringError(RuntimeError):
    """The score cannot be computed from this table. The message is fixed and user-safe."""


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _ratio(matched: int, total: int) -> float:
    """No requirement of this kind → nothing is missing, so the factor is 1.0 (not a zero)."""
    if total == 0:
        return 1.0
    return matched / total


def _cert_key(name: str) -> str:
    return _CERT_NOISE.sub("", name.casefold())


def band_for(
    score: float,
    *,
    required_gap: bool,
    cert_gate: float,
    config: ScoringConfig = SCORING,
) -> Band:
    """The documented bands, in order. `strong` also needs no gap and the certificate gate."""
    if score >= config.strong_score and not required_gap and cert_gate == 1.0:
        return "strong"
    if score >= config.moderate_score:
        return "moderate"
    return "weak"


def score_match_table(
    table: MatchTable,
    *,
    years_required: float | None = None,
    years_evidence: float | None = None,
    seniority_delta: int | None = 0,
    required_certifications: Sequence[str] = (),
    held_certifications: Sequence[str] = (),
    config: ScoringConfig = SCORING,
) -> ScoreResult:
    """Compute the score from the match table and the experience/certificate inputs."""
    if seniority_delta is None:
        # The candidate's level is an input we do not have (an empty `roles` list, T-064): use the
        # worst case. A silent 0 would mean "at the same level" and raise the score (T-079).
        seniority_value = 1
    elif seniority_delta in (-1, 0, 1):
        seniority_value = seniority_delta
    else:
        raise ValueError("seniority_delta must be None, -1, 0 or +1")

    named = (
        len(table.matched)
        + len(table.missing)
        + len([row for row in table.unmapped if row.side == "requirement"])
    )
    resolvable = len(table.matched) + len(table.missing)
    if named > 0 and resolvable == 0:
        # Every requirement was a catalogue question. Scoring this would say "100 % coverage",
        # which is a lie about a job nothing was evaluated against.
        raise ScoringError(
            "This job's requirements could not be matched against the skill catalogue."
        )

    required_rows = [row for row in table.matched + table.missing if row.required]
    nice_rows = [row for row in table.matched + table.missing if not row.required]
    required_matched = sum(1 for row in table.matched if row.required)
    nice_matched = sum(1 for row in table.matched if not row.required)

    required_coverage = _ratio(required_matched, len(required_rows))
    nice_to_have = _ratio(nice_matched, len(nice_rows))

    if years_required is None or years_evidence is None:
        experience_delta = 0.0
    else:
        experience_delta = _clamp(float(years_required) - float(years_evidence), -1.0, 1.0)

    experience_fit = _clamp(
        1.0 - (max(0.0, experience_delta) + max(0.0, float(seniority_value))) / 2.0,
        0.0,
        1.0,
    )

    held_keys = {_cert_key(name) for name in held_certifications}
    checks = [
        CertificationCheck(name=name, required=True, held=_cert_key(name) in held_keys)
        for name in required_certifications
    ]
    cert_gate = 1.0 if all(check.held for check in checks) else 0.0

    factors = ScoreFactors(
        required_coverage=required_coverage,
        nice_to_have=nice_to_have,
        experience_fit=experience_fit,
        cert_gate=cert_gate,
        experience_delta=experience_delta,
        seniority_delta=int(seniority_value),
    )

    raw = 100.0 * (
        config.required_coverage * required_coverage
        + config.nice_to_have * nice_to_have
        + config.experience_fit * experience_fit
        + config.cert_gate * cert_gate
    )
    score = round(raw, 1)
    required_gap = required_matched < len(required_rows)

    return ScoreResult(
        score=score,
        band=band_for(score, required_gap=required_gap, cert_gate=cert_gate, config=config),
        factors=factors,
        weights_version=config.version,
        required_total=len(required_rows),
        required_matched=required_matched,
        nice_total=len(nice_rows),
        nice_matched=nice_matched,
        unmapped_requirements=len([row for row in table.unmapped if row.side == "requirement"]),
        required_gap=required_gap,
        certifications=checks,
        # The stored +1 cannot say whether a level was read or degraded (T-079). Carry the fact on
        # the result, not the factors, so the pinned factor fingerprint moves neither the score nor
        # the golden contract (T-080).
        seniority_unread=seniority_delta is None,
    )


def recompute_score(
    factors: ScoreFactors | Mapping[str, float],
    *,
    config: ScoringConfig = SCORING,
) -> float:
    """The arithmetic check: the stored factors must reproduce the stored score exactly."""
    values = (
        factors.model_dump()
        if isinstance(factors, ScoreFactors)
        else ScoreFactors.model_validate(factors).model_dump()
    )
    raw = 100.0 * (
        config.required_coverage * float(values["required_coverage"])
        + config.nice_to_have * float(values["nice_to_have"])
        + config.experience_fit * float(values["experience_fit"])
        + config.cert_gate * float(values["cert_gate"])
    )
    return round(raw, 1)
