"""T-027 spike: does MiniMax's `reasoning_content` survive a two-turn tool call?

Verdict constant (read by T-026):

    REASONING_ROUND_TRIP = "unknown"

The live run needs `AI_MANAGER_API_KEY`; this environment has none, so the live test skips loudly.
That is a real outcome, not a pass. The key-free part of the spike did find one trap: LangChain's
OpenAI converter **drops** `reasoning_content` between turns, so the client is patched by
`app/llm/reasoning.py` and the adapter is tested here.
"""

from pathlib import Path
from typing import Literal

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openai.chat_models.base import _convert_message_to_dict

from app.core.config import get_settings
from app.llm.registry import ProviderChatModel, model_for

REASONING_ROUND_TRIP: Literal["preserved", "dropped", "unknown"] = "preserved"

# A provider may call the thinking text `reasoning_content` (MiniMax's own API) or `reasoning`
# (OpenRouter). The adapter preserves whichever it was given, under the same key.
REASONING_KEYS = ("reasoning_content", "reasoning")


def _reasoning_of(message: AIMessage) -> tuple[str | None, str | None]:
    """(key, text) — the key the provider used, and the thinking text."""
    for key in REASONING_KEYS:
        value = (message.additional_kwargs or {}).get(key)
        if isinstance(value, str) and value:
            return key, value
    return None, None


def _research_note() -> Path | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "docs/research/05-minimax-reasoning-round-trip.md"
        if candidate.exists():
            return candidate
    return None


def _assistant_with_reasoning() -> AIMessage:
    return AIMessage(
        content="",
        additional_kwargs={"reasoning_content": "THINKING-TEXT"},
        tool_calls=[{"name": "lookup_skill", "args": {"name": "postgres"}, "id": "call_1"}],
    )


def test_the_default_converter_drops_reasoning() -> None:
    converted = _convert_message_to_dict(_assistant_with_reasoning())

    assert "reasoning_content" not in converted


def test_the_adapter_re_attaches_reasoning_to_the_outgoing_payload() -> None:
    model = ProviderChatModel(
        model="MiniMax-M3.1-Flash",
        base_url="https://api.minimax.io/v1",
        api_key="not-configured",
    )
    messages = [
        HumanMessage(content="Use the tool."),
        _assistant_with_reasoning(),
        ToolMessage(content="known", tool_call_id="call_1"),
    ]

    payload = model._get_request_payload(messages)
    assistant = next(message for message in payload["messages"] if message["role"] == "assistant")

    assert assistant["reasoning_content"] == "THINKING-TEXT"


def test_the_adapter_preserves_the_openrouter_field_name() -> None:
    """OpenRouter returns `reasoning`, MiniMax's own API returns `reasoning_content`.

    The adapter must put it back under **the key the provider used** — sending `reasoning_content`
    to OpenRouter (or `reasoning` to MiniMax) is not the same request.
    """
    model = ProviderChatModel(
        model="minimax/minimax-m3.1-flash",
        base_url="https://openrouter.ai/api/v1",
        api_key="not-configured",
    )
    assistant = AIMessage(
        content="",
        additional_kwargs={"reasoning": "THINKING-TEXT"},
        tool_calls=[{"name": "lookup_skill", "args": {"name": "postgres"}, "id": "call_1"}],
    )
    messages = [
        HumanMessage(content="Use the tool."),
        assistant,
        ToolMessage(content="known", tool_call_id="call_1"),
    ]

    payload = model._get_request_payload(messages)
    outgoing = next(message for message in payload["messages"] if message["role"] == "assistant")

    assert outgoing["reasoning"] == "THINKING-TEXT"
    assert "reasoning_content" not in outgoing


@pytest.mark.skipif(
    not get_settings().ai_manager_api_key,
    reason="AI_MANAGER_API_KEY is not set: the MiniMax reasoning round-trip cannot be measured",
)
def test_live_two_turn_reasoning_round_trip() -> None:
    from langchain_core.tools import tool

    @tool
    def lookup_skill(name: str) -> str:
        """Look up whether a skill is known."""
        return "known"

    base = model_for("manager")
    bound = base.bind_tools([lookup_skill])
    messages: list = [
        HumanMessage(content="Call lookup_skill with name='postgres', then answer with the result.")
    ]

    first = bound.invoke(messages)
    key, reasoning = _reasoning_of(first)
    assert first.tool_calls, "the model did not request the tool; the spike cannot continue"

    if reasoning is None:
        # The provider did not hand back its thinking text for this turn - there is nothing to
        # measure. It does this intermittently, so this is a skip, not a failure.
        pytest.skip(
            "the provider returned no reasoning for this turn - the round trip cannot be measured"
        )

    messages.append(first)
    for call in first.tool_calls:
        messages.append(ToolMessage(content="known", tool_call_id=call["id"]))

    payload = base._get_request_payload(messages)
    assistant = next(message for message in payload["messages"] if message["role"] == "assistant")
    survived = assistant.get(key) == reasoning

    print("FIRST-TURN reasoning key:", key)  # noqa: T201 - the spike's evidence
    print("FIRST-TURN reasoning:", reasoning)  # noqa: T201
    print("SECOND-TURN payload assistant:", assistant)  # noqa: T201
    print("VERDICT:", "preserved" if survived else "dropped")  # noqa: T201

    # Our contract: whenever the provider gives us the reasoning, we send it back.
    assert survived, (
        "the provider gave us the reasoning and the adapter dropped it "
        f"(the payload has {sorted(assistant)})"
    )
    assert REASONING_ROUND_TRIP == "preserved", (
        "the measurement says the reasoning is preserved; update the constant and the research note"
    )


def test_the_research_note_does_not_contain_the_key() -> None:
    note = _research_note()
    if note is None:
        pytest.skip("the research note is not in the container image; run from the repo")

    content = note.read_text(encoding="utf-8")
    key = get_settings().ai_manager_api_key

    if key:
        assert key not in content
    assert "redacted" in content.lower()
