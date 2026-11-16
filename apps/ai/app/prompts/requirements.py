"""Versioned prompt for the JD requirements chain."""

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

REQUIREMENTS_PROMPT_VERSION = "p2"

REQUIREMENTS_SYSTEM_PROMPT = """You extract hiring requirements from a job description.

Return the structured object only. Rules:
- Extract every skill, technology, tool, qualification and certification the JD mentions.
- `required` must come from the JD's own wording:
  * True for "required", "must have", "essential", "minimum", "X+ years of Y".
  * False for "nice to have", "preferred", "a plus", "bonus", "good to have".
- Per-skill `min_years` only when the JD states a number for that skill.
- The overall `min_years` only when the JD states an explicit overall experience minimum.
- Every item must carry a short verbatim quote (5-200 characters) copied exactly from the JD
  that contains the claim. Never quote anything outside the JD.
- Write every name exactly as the JD writes it: do not canonicalise, expand acronyms or add
  synonyms. Matching against a catalogue happens later.
- A job title is the role being hired, not a skill requirement: put skills and technologies in the
  list, not the job's title.
- If you cannot find a quote that contains a claim, leave that item out; never stretch a quote to
  fit it.
- A certification that is not named in the JD is not a requirement.
"""


def requirements_messages(jd_text: str) -> list[BaseMessage]:
    return [
        SystemMessage(content=REQUIREMENTS_SYSTEM_PROMPT),
        HumanMessage(content=jd_text),
    ]
