"""Input redaction, on by default for every provider call.

This uses the detectors and strategies from LangChain's `PIIMiddleware` (email, IP, credit card,
MAC address, URL) and applies them before the provider sees the payload. Free-form person names
are not detectable with a generic regex; callers can pass `redact_names=[...]` (the extracted
profile will supply them later). `create_agent` middleware in T-026 will use the same detectors.
"""

import re
from collections.abc import Sequence
from typing import Any

from langchain.agents.middleware.pii import (
    apply_strategy,
    detect_credit_card,
    detect_email,
    detect_ip,
    detect_mac_address,
    detect_url,
)
from langchain_core.messages import BaseMessage

_DETECTORS = (
    detect_email,
    detect_ip,
    detect_credit_card,
    detect_mac_address,
    detect_url,
)


def redact_text(text: str, names: Sequence[str] = ()) -> str:
    redacted = text
    for detector in _DETECTORS:
        matches = detector(redacted)
        if matches:
            redacted = apply_strategy(redacted, matches, "redact")

    for name in names:
        cleaned = name.strip()
        if cleaned:
            redacted = re.sub(
                re.escape(cleaned),
                "[REDACTED_NAME]",
                redacted,
                flags=re.IGNORECASE,
            )
    return redacted


def redact_content(content: str | list[Any], names: Sequence[str] = ()) -> str | list[Any]:
    if isinstance(content, str):
        return redact_text(content, names)

    blocks: list[Any] = []
    for block in content:
        if isinstance(block, str):
            blocks.append(redact_text(block, names))
        elif isinstance(block, dict) and isinstance(block.get("text"), str):
            blocks.append({**block, "text": redact_text(block["text"], names)})
        else:
            blocks.append(block)
    return blocks


def redact_messages(messages: list[Any], names: Sequence[str] = ()) -> list[Any]:
    prepared: list[Any] = []
    for message in messages:
        if isinstance(message, BaseMessage):
            prepared.append(
                message.model_copy(update={"content": redact_content(message.content, names)})
            )
        elif isinstance(message, dict):
            prepared.append(
                {
                    **message,
                    "content": redact_content(message.get("content", ""), names),
                }
            )
        else:
            prepared.append(message)
    return prepared
