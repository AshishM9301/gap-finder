"""Versioned prompts for the profile chain."""

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

PROFILE_PROMPT_VERSION = "p1"

PROFILE_SYSTEM_PROMPT = """You extract a candidate profile from a resume or CV.

Return the structured object only. Rules:
- Use only facts that appear in the document. Never guess or add outside knowledge.
- Every skill, role, education entry and certification must carry a short verbatim quote
  (5-200 characters) copied exactly from the document. The quote must contain the claim.
- Years of professional experience: use an explicit statement, or calculate from the employment
  dates. Quote the sentence or dates you used.
- A certification that is not named in the document is not in the profile.
- Normalise skill names (e.g. "PostgreSQL") but keep the quote verbatim.
"""


def profile_messages(document_text: str) -> list[BaseMessage]:
    return [
        SystemMessage(content=PROFILE_SYSTEM_PROMPT),
        HumanMessage(content=document_text),
    ]
