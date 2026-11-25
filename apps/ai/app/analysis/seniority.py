"""The seniority ladder: title words → a level. A table, not a model call.

`seniority_delta = clamp(jd level - candidate level, -1, +1)`. It is **0 when the JD states no
level**, and **0 when a profile with roles states no ladder word**: the role is still an input the
analysis judged. A profile with **no roles at all** is a different thing — the scan leaves `roles`
empty by contract (T-064), so the candidate side is an input we do not have. The function returns
`None` there, and the scorer resolves it to the conservative value, never to a free pass (T-079).
Positive means the candidate is under the JD's level; negative means over (not a penalty).
"""

import re

from app.schemas.profile import CandidateProfile

#: Higher is more senior. "lead" and "staff" share a rung on purpose: both are IC leadership.
TITLE_LEVELS: dict[str, int] = {
    "intern": 1,
    "trainee": 1,
    "apprentice": 1,
    "junior": 2,
    "jr": 2,
    "graduate": 2,
    "entry": 2,
    "mid": 3,
    "midlevel": 3,
    "intermediate": 3,
    "senior": 4,
    "sr": 4,
    "staff": 5,
    "lead": 5,
    "principal": 6,
    "architect": 6,
    "head": 7,
    "director": 7,
    "vp": 7,
    "vice president": 7,
    "chief": 8,
    "cto": 8,
}


def _pattern(word: str) -> re.Pattern[str]:
    return re.compile(rf"\b{re.escape(word)}\b")


_PATTERNS = {word: _pattern(word) for word in TITLE_LEVELS}
_PATTERNS_CASED = {
    word: re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE) for word in TITLE_LEVELS
}


def level_for(text: str) -> int | None:
    """The highest ladder level whose word appears in `text`, or None."""
    lowered = text.casefold()
    found = [TITLE_LEVELS[word] for word, pattern in _PATTERNS.items() if pattern.search(lowered)]
    return max(found) if found else None


def level_span(text: str) -> tuple[int, int, int] | None:
    """The highest level `text` states, and the **span of the word that states it** (T-064).

    A deterministic scan must be able to point at what it read. The word is the evidence, so
    `level_span("Senior Backend Engineer")` returns the span of `Senior` and level 4. Ties go to the
    first occurrence in document order; the walk over `sorted(TITLE_LEVELS)` makes the result
    reproducible. What a word *means* in its sentence (a title, a negation, an employer) is not
    decided here — that is the ambiguity triage's job (T-066).
    """
    best: tuple[int, int, int] | None = None
    for word in sorted(TITLE_LEVELS):
        match = _PATTERNS_CASED[word].search(text)
        if match is None:
            continue
        candidate = (match.start(), match.end(), TITLE_LEVELS[word])
        if (
            best is None
            or candidate[2] > best[2]
            or (candidate[2] == best[2] and candidate[0] < best[0])
        ):
            best = candidate
    return best


def candidate_level(profile: CandidateProfile) -> int | None:
    levels = [level_for(role.title) for role in profile.roles]
    known = [level for level in levels if level is not None]
    return max(known) if known else None


def jd_level(jd_text: str) -> int | None:
    return level_for(jd_text)


def seniority_delta(
    jd_text: str,
    profile: CandidateProfile,
    *,
    level: int | None = None,
) -> int | None:
    """Clamped to -1 / 0 / +1, or **None** when the candidate's level is an absent input.

    `level` is the scan's own reading (`ScanResult.level`). The scan leaves `roles` empty by
    contract (T-064), so a caller that scores a scan profile passes it and the level the document
    stated is used — no role is invented. Without it, an empty `roles` list is the scan's
    deliberate blank: return `None`, not 0, so the scorer can degrade conservatively (T-079).

    A profile that **does** carry roles keeps the documented 0 when its titles state no ladder
    word: the role itself is the input the analysis judged, the ladder just has no rung for it.
    A JD that states no level is 0 for every profile — there is nothing to compare.
    """
    required = jd_level(jd_text)
    if required is None:
        return 0
    held = candidate_level(profile)
    if held is None:
        held = level
    if held is None:
        return None if not profile.roles else 0
    return max(-1, min(1, required - held))
