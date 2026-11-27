"""T-082: an absent model is a smaller report, never a wrong one.

The fallback narrative ships with the report (T-071); the late polish is optional. A local backend
that is down, has no key, or answers nothing must not change a number or invent a claim.
"""

import logging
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


async def test_a_failed_polish_is_logged_by_class_and_never_by_its_text(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    marker = "Alice earns 120k at ACME"  # user text: must never reach a log line

    async def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError(marker)

    monkeypatch.setattr("app.analysis.narrative.call_model", _boom)
    caplog.set_level(logging.WARNING, logger="app.analysis.narrative")
    job_id = uuid.uuid4()

    polished = await polish_narrative(
        db=None,  # type: ignore[arg-type]
        job_id=job_id,
        score=72.5,
        band="moderate",
        factors=FACTORS,
        gaps=[marker],
        unmapped=[],
        certifications=[],
    )

    assert polished is None
    assert "late_polish_failed" in caplog.text
    assert "RuntimeError" in caplog.text  # the class is the trace
    assert str(job_id) in caplog.text
    assert marker not in caplog.text  # the message and the facts stay out of the logs
