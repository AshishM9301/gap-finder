"""Versioned prompt for the JD requirements chain."""

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

#: `p4` (T-068): the prompt numbers its own lines, so the model **reads** the number — no counting
#: (`p3`) and no copying (`p2`). Counting was the reasoning that ate the saving.
REQUIREMENTS_PROMPT_VERSION = "p4"

REQUIREMENTS_SYSTEM_PROMPT = """You extract hiring requirements from a job description.

Return the structured object only. Rules:
- List every skill, technology, tool, qualification and certification the JD mentions. A missed
  requirement is a missed gap: completeness matters more than brevity.
- `required` must come from the JD's own wording:
  * True for "required", "must have", "essential", "minimum", "X+ years of Y".
  * False for "nice to have", "preferred", "a plus", "bonus", "good to have".
- Per-skill `min_years` only when the JD states a number for that skill.
- The overall `min_years` only when the JD states an explicit overall experience minimum.
- Every item must carry `line`: the number printed beside the JD line that states the claim, e.g.
  12 for a line shown as "12 | ...". Read the number off; do not count lines. The
  [[section: ...]] annotation lines carry no number and are not document lines.
- Never quote the JD: the application finds the text itself.
- Write every name exactly as the JD writes it: do not canonicalise, expand acronyms or add
  synonyms. Matching against a catalogue happens later.
- A job title is the role being hired, not a skill requirement: put skills and technologies in the
  list, not the job's title.
- If the JD does not state a claim, leave that item out; never invent one.
- A certification that is not named in the JD is not a requirement.
"""


def requirements_messages(jd_text: str) -> list[BaseMessage]:
    return [
        SystemMessage(content=REQUIREMENTS_SYSTEM_PROMPT),
        HumanMessage(content=jd_text),
    ]
