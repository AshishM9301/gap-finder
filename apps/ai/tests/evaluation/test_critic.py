"""T-035: the critic — advisory, structured, on a different model, blind to the document."""

import uuid

from langchain_core.messages import AIMessage
from sqlalchemy import delete, select

from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.evaluation import CriticVerdict, critique, facts_for_critic
from app.llm.registry import model_for

REPORT = {
    "score": 72.5,
    "band": "moderate",
    "factors": {"required_coverage": 0.5},
    "matched": [{"skill": "python", "jd_evidence": "SECRET-EVIDENCE-MARKER"}],
    "missing": [
        {
            "skill": "kubernetes",
            "required": True,
            "importance": 0.9,
            "jd_evidence": "SECRET-EVIDENCE-MARKER",
        }
    ],
    "certs_required": [{"name": "CKA", "required": True, "held": False}],
    "tips": ["Learn Kubernetes."],
    "fit_summary": "A moderate read.",
}


class _Judge:
    model_name = "fake-judge"

    def __init__(self, content: str) -> None:
        self.content = content

    async def ainvoke(self, _messages):
        return AIMessage(
            content=self.content,
            usage_metadata={"input_tokens": 3, "output_tokens": 3, "total_tokens": 6},
        )


def test_the_judge_is_a_different_model_from_the_generator() -> None:
    judge = model_for("judge")
    worker = model_for("worker")

    assert judge.model_name != worker.model_name


async def test_the_critic_parses_a_verdict() -> None:
    async with async_session_factory() as session:
        verdict = await critique(
            session,
            job_id=uuid.uuid4(),
            report=REPORT,
            model=_Judge('{"verdict": "reject", "rationale": "The tips ignore the gap."}'),
        )

    assert verdict == CriticVerdict(verdict="reject", rationale="The tips ignore the gap.")


async def test_an_unparseable_verdict_is_none() -> None:
    async with async_session_factory() as session:
        verdict = await critique(
            session,
            job_id=uuid.uuid4(),
            report=REPORT,
            model=_Judge("I think it is fine."),
        )

    assert verdict is None


async def test_the_critic_records_its_own_ledger_row(migrated_schema: None) -> None:
    job_id = uuid.uuid4()
    async with async_session_factory() as session:
        verdict = await critique(
            session,
            job_id=job_id,
            report=REPORT,
            model=_Judge('{"verdict": "accept", "rationale": "Consistent."}'),
        )

    async with async_session_factory() as session:
        row = await session.scalar(select(LLMCall).where(LLMCall.job_id == job_id))
        await session.execute(delete(LLMCall).where(LLMCall.job_id == job_id))
        await session.commit()

    assert verdict is not None
    assert row is not None
    assert row.step == "critic"
    assert row.role == "judge"
    assert row.model == "fake-judge"


def test_the_critic_does_not_see_the_evidence_text() -> None:
    facts = facts_for_critic(REPORT)

    assert "SECRET-EVIDENCE-MARKER" not in facts
    assert "kubernetes" in facts
    assert "72.5" in facts
