"""Preserve a provider's reasoning across turns.

Two providers, two field names, and two places where the reasoning is lost:

* **The response side.** The OpenAI client keeps a message's unknown fields in `model_extra`, but
  LangChain only copies the fields in `model_fields_set` into `additional_kwargs`. A provider that
  returns `reasoning` (OpenRouter) or `reasoning_content` (MiniMax's own API) therefore loses the
  reasoning *before* any adapter can see it. `_create_chat_result` is overridden to move it across.

* **The payload side.** The outgoing request is rebuilt from the messages, and the reasoning is not
  part of that. `_get_request_payload` is overridden to put it back — under **the same key the
  provider used**, because MiniMax's own API expects `reasoning_content` and OpenRouter expects
  `reasoning`.

T-027's spike proves the round trip; the live verdict lives in
`docs/research/05-minimax-reasoning-round-trip.md`.
"""

from typing import Any

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI

# The keys a provider may use for the thinking text, in either direction.
_REASONING_KEYS = ("reasoning_content", "reasoning")


def _reasoning_from_response(response: Any) -> dict[str, str]:
    """Pull the reasoning out of the provider's extra message fields."""
    found: dict[str, str] = {}
    try:
        if isinstance(response, dict):
            choices = response.get("choices") or []
            for choice in choices:
                message = choice.get("message") if isinstance(choice, dict) else None
                if not isinstance(message, dict):
                    continue
                for key in _REASONING_KEYS:
                    value = message.get(key)
                    if isinstance(value, str) and value:
                        found[key] = value
            return found

        for choice in getattr(response, "choices", None) or []:
            message = getattr(choice, "message", None)
            extra = getattr(message, "model_extra", None) or {}
            for key in _REASONING_KEYS:
                value = extra.get(key)
                if isinstance(value, str) and value:
                    found[key] = value
    except Exception:
        return {}
    return found


class ReasoningPreservingChatOpenAI(ChatOpenAI):
    """Keep the reasoning on the way in and put it back on the way out."""

    def _create_chat_result(self, response: Any, generation_info: Any = None) -> Any:
        result = super()._create_chat_result(response, generation_info)
        reasoning = _reasoning_from_response(response)
        if not reasoning:
            return result
        for generation in getattr(result, "generations", None) or []:
            message = getattr(generation, "message", None)
            if isinstance(message, AIMessage):
                message.additional_kwargs = {**message.additional_kwargs, **reasoning}
        return result

    def _get_request_payload(
        self,
        input_: Any,
        *,
        stop: list[str] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)

        source_messages = self._convert_input(input_).to_messages()
        outgoing = payload.get("messages") or []
        for source, target in zip(source_messages, outgoing, strict=False):
            if not isinstance(source, AIMessage):
                continue
            extra = source.additional_kwargs or {}
            for key in _REASONING_KEYS:
                reasoning = extra.get(key)
                if isinstance(reasoning, str) and reasoning:
                    # Same key the provider used: MiniMax wants `reasoning_content`,
                    # OpenRouter wants `reasoning`.
                    target[key] = reasoning
        return payload
