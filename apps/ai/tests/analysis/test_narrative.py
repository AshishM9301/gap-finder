"""T-080: the model's prose must be given the fact that a factor was degraded.

The narrative never sees the document. If it is handed only `experience_fit: 0.500` and
`seniority_delta: 1`, it can invent a reason ("your experience is light") that is not true — the
lower fit came from an input we could not read. The prompt carries that fact instead.
"""

from app.analysis.narrative import NARRATIVE_SYSTEM_PROMPT, facts_for_prompt

FACTORS = {
    "required_coverage": 0.5,
    "nice_to_have": 1.0,
    "experience_fit": 0.5,
    "cert_gate": 1.0,
    "experience_delta": 0.0,
    "seniority_delta": 1,
}


def _facts(*, unread: bool) -> str:
    return facts_for_prompt(
        score=70.0,
        band="moderate",
        factors={**FACTORS, "seniority_unread": unread},
        gaps=["Docker"],
        unmapped=[],
        certifications=[],
    )


def test_an_unread_level_is_stated_as_a_limitation_in_the_facts() -> None:
    facts = _facts(unread=True)

    assert "seniority input: not read" in facts
    assert "under-level" in facts
    assert "invent a reason" in facts


def test_a_level_that_was_read_adds_no_limitation() -> None:
    facts = _facts(unread=False)

    assert "seniority input: not read" not in facts
    assert "do not call them under-level" not in facts
    assert "seniority_delta: 1" in facts


def test_the_system_prompt_forbids_turning_a_default_into_a_claim() -> None:
    assert "not read" in NARRATIVE_SYSTEM_PROMPT
    assert "under-level" in NARRATIVE_SYSTEM_PROMPT
