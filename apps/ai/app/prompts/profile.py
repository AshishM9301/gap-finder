"""Versioned prompts for the profile chain."""

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

PROFILE_PROMPT_VERSION = "p2"

PROFILE_SYSTEM_PROMPT = """You extract a candidate profile from a resume or CV.

Return the structured object only. Rules:
- Use only facts that appear in the document. Never guess or add outside knowledge.
- Every skill, role, education entry and certification must carry a short verbatim quote
  (5-200 characters) copied exactly from the document. The quote must contain the claim.
- Write every name exactly as the document writes it: do not canonicalise, expand acronyms or add
  synonyms. "Postgres" stays "Postgres", "K8s" stays "K8s" - matching against a catalogue happens
  later and needs the document's own spelling, not yours.
- A job title belongs in `roles`, never in `skills` (nor does an employer or a location): a title is
  what the person did, a skill is what they can do.
- If you cannot find a quote that contains a claim, leave that item out; never stretch a quote to
  fit it.
- Years of professional experience: use an explicit statement, or calculate from the employment
  dates. Quote the sentence or dates you used.
- A certification that is not named in the document is not in the profile.
"""


def profile_messages(document_text: str) -> list[BaseMessage]:
    return [
        SystemMessage(content=PROFILE_SYSTEM_PROMPT),
        HumanMessage(content=document_text),
    ]
