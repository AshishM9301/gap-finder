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

REASONING_ROUND_TRIP: Literal["preserved", "dropped", "unknown"] = "unknown"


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
    reasoning = (first.additional_kwargs or {}).get("reasoning_content")
    assert first.tool_calls, "the model did not request the tool; the spike cannot continue"

    messages.append(first)
    for call in first.tool_calls:
        messages.append(ToolMessage(content="known", tool_call_id=call["id"]))

    payload = base._get_request_payload(messages)
    assistant = next(message for message in payload["messages"] if message["role"] == "assistant")
    survived = bool(reasoning) and assistant.get("reasoning_content") == reasoning

    print("FIRST-TURN reasoning_content:", reasoning)  # noqa: T201 - the spike's evidence
    print("SECOND-TURN payload assistant:", assistant)  # noqa: T201
    print("VERDICT:", "preserved" if survived else "dropped")  # noqa: T201

    assert reasoning, "MiniMax returned no reasoning_content; the verdict is unknown, not dropped"
    if REASONING_ROUND_TRIP not in ("unknown",):
        assert survived is (REASONING_ROUND_TRIP == "preserved")


def test_the_research_note_does_not_contain_the_key() -> None:
    note = _research_note()
    if note is None:
        pytest.skip("the research note is not in the container image; run from the repo")

    content = note.read_text(encoding="utf-8")
    key = get_settings().ai_manager_api_key

    if key:
        assert key not in content
    assert "redacted" in content.lower()
