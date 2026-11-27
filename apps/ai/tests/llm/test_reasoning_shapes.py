"""T-082: reasoning arrives in whatever shape the backend uses, and survives the next turn.

The structured extraction path is deterministic now (T-081); the only model turns left are prose.
A local backend's thinking field must never break the answer or the round trip (T-027).
"""

from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.llm.reasoning import ReasoningPreservingChatOpenAI, _reasoning_from_response

VALUES = [
    ("reasoning_content", "minimax scratchpad"),
    ("reasoning", "openrouter scratchpad"),
    ("thinking", "ollama scratchpad"),
    ("reasoning_details", [{"type": "reasoning", "text": "gateway scratchpad"}]),
]


def _response(key: str, value: object) -> SimpleNamespace:
    message = SimpleNamespace(model_extra={key: value})
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.mark.parametrize(("key", "value"), VALUES)
def test_reasoning_is_read_from_the_backends_own_field(key: str, value: object) -> None:
    found = _reasoning_from_response(_response(key, value))

    assert found.get(key) == value


@pytest.mark.parametrize(("key", "value"), VALUES)
def test_reasoning_is_sent_back_under_the_same_key(key: str, value: object) -> None:
    model = ReasoningPreservingChatOpenAI(model="local-model", api_key="not-configured")
    previous = AIMessage(content="answer", additional_kwargs={key: value})

    payload = model._get_request_payload([previous, HumanMessage(content="next")])

    assert payload["messages"][0][key] == value
    assert payload["messages"][1]["content"] == "next"


def test_an_empty_or_unknown_reasoning_field_is_ignored() -> None:
    found = _reasoning_from_response(_response("thinking", {"unexpected": "object"}))

    assert found == {}
