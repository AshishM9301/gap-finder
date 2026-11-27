"""T-082: an absent model is a smaller report, never a wrong one.

The fallback narrative ships with the report (T-071); the late polish is optional. A local backend
that is down, has no key, or answers nothing must not change a number or invent a claim.
"""

import uuid

import pytest

from app.analysis.narrative import fallback_narrative, polish_narrative

FACTORS = {
    "required_coverage": 0.5,
    "nice_to_have": 1.0,
    "experience_fit": 0.5,
    "cert_gate": 1.0,
    "experience_delta": 0.0,
    "seniority_delta": 0,
}


@pytest.mark.parametrize("error", [RuntimeError("no reachable model"), ValueError("bad answer")])
async def test_an_absent_or_bad_model_leaves_the_deterministic_prose(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    async def _boom(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr("app.analysis.narrative.call_model", _boom)

    polished = await polish_narrative(
        db=None,  # type: ignore[arg-type]
        job_id=uuid.uuid4(),
        score=72.5,
        band="moderate",
        factors=FACTORS,
        gaps=["Kubernetes"],
        unmapped=[],
        certifications=[],
    )

    assert polished is None  # the late pass is skipped, not replaced by a second guess
    fallback = fallback_narrative(band="moderate", gaps=["Kubernetes"], certifications=[])
    assert fallback.fit_summary.startswith("Moderate fit")
    assert fallback.tips and "Kubernetes" in fallback.tips[0]
