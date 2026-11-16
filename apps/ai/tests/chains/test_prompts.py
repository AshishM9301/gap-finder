"""T-047: the prompts say what the validator enforces.

The chain's rule is "the claim must be inside its quote", and the catalogue (not the model) is what
canonicalises a name. A prompt that asks the model to normalise is asking it to do the
canonicaliser's job badly — and to cite a name the document never wrote.
"""

from app.chains.support import REPAIR_PROMPT, RetryableFailure, repair_messages
from app.prompts.profile import PROFILE_SYSTEM_PROMPT
from app.prompts.requirements import REQUIREMENTS_SYSTEM_PROMPT


def test_neither_prompt_asks_for_canonicalisation() -> None:
    for prompt in (PROFILE_SYSTEM_PROMPT, REQUIREMENTS_SYSTEM_PROMPT):
        lowered = prompt.lower()
        assert "do not canonicalise" in lowered
        assert "normalise" not in lowered


def test_both_prompts_ask_for_the_documents_own_spelling() -> None:
    for prompt in (PROFILE_SYSTEM_PROMPT, REQUIREMENTS_SYSTEM_PROMPT):
        assert "exactly as the" in prompt.lower()


def test_the_profile_prompt_keeps_job_titles_out_of_skills() -> None:
    lowered = PROFILE_SYSTEM_PROMPT.lower()

    assert "job title belongs in `roles`" in lowered
    assert "never in `skills`" in lowered


def test_the_repair_prompt_changes_the_claim_not_the_quote() -> None:
    lowered = REPAIR_PROMPT.lower()

    assert "change the claim" in lowered
    assert "never invent" in lowered
    assert "exactly as the document spells it" in lowered


def test_the_repair_prompt_asks_for_character_for_character_and_names_the_claim() -> None:
    messages = repair_messages(
        [], RetryableFailure("The fixed reason.", claim="years of experience")
    )
    text = messages[0].content

    assert "character for character" in text
    assert "'+'" in text
    assert "The claim that failed: years of experience." in text
    assert "The fixed reason." in text
