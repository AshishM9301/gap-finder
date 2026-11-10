"""Preserve MiniMax's `reasoning_content` across turns.

LangChain's OpenAI message converter drops `additional_kwargs["reasoning_content"]`, so a
multi-turn tool conversation loses the thinking between turns (T-027 proves the drop in
`tests/spike`). This subclass re-attaches it on the outgoing payload, where MiniMax expects it.
"""

from typing import Any

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI


class ReasoningPreservingChatOpenAI(ChatOpenAI):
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
            reasoning = (source.additional_kwargs or {}).get("reasoning_content")
            if reasoning:
                target["reasoning_content"] = reasoning
        return payload
