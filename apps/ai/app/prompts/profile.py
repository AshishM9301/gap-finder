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


# --- the judgement call (T-066) ------------------------------------------------------------------
#
# The prompt carries **only** what the deterministic triage handed it: a claim, the rule that made
# its sentence ambiguous, and the sentence itself. It never carries the document.

JUDGEMENT_PROMPT_VERSION = "j1"

JUDGEMENT_SYSTEM_PROMPT = """You read single sentences from a resume and decide how each named
item is supported.

For every item below, return one verdict with the item's number as `index`:
- "evidenced": the sentence says the person did, built, shipped, used, maintained or led it.
- "mentioned": the sentence names it without claiming the person used it - a meetup attended, an
  interest, a plan, a product they bought.
- "negated": the sentence says the person did not use it or lacks it, or the item is really an
  employer name or a job title rather than a skill.

Return every item exactly once, in order, and nothing else. Do not explain your answer and do not
quote anything beyond the item's own sentence."""


def judgement_messages(items: list[tuple[int, str, str, str]]) -> list[BaseMessage]:
    """The small request: `(number, claim, trigger, sentence)` per ambiguous span, numbered 1..N."""
    lines = ["Items to judge:", ""]
    for number, claim, trigger, sentence in items:
        lines.append(f"Item {number}")
        lines.append(f"claim: {claim}")
        lines.append(f"ambiguous because: {trigger}")
        lines.append(f"sentence: {sentence}")
        lines.append("")
    return [
        SystemMessage(content=JUDGEMENT_SYSTEM_PROMPT),
        HumanMessage(content="\n".join(lines).strip()),
    ]
