"""The seniority ladder: title words → a level. A table, not a model call.

`seniority_delta = clamp(jd level - candidate level, -1, +1)`, and **0 when either side states no
title**. Positive means the candidate is under the JD's level; negative means over (not a penalty).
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


def level_for(text: str) -> int | None:
    """The highest ladder level whose word appears in `text`, or None."""
    lowered = text.casefold()
    found = [TITLE_LEVELS[word] for word, pattern in _PATTERNS.items() if pattern.search(lowered)]
    return max(found) if found else None


def candidate_level(profile: CandidateProfile) -> int | None:
    levels = [level_for(role.title) for role in profile.roles]
    known = [level for level in levels if level is not None]
    return max(known) if known else None


def jd_level(jd_text: str) -> int | None:
    return level_for(jd_text)


def seniority_delta(jd_text: str, profile: CandidateProfile) -> int:
    """Clamped to -1 / 0 / +1; 0 when either side states no level."""
    required = jd_level(jd_text)
    held = candidate_level(profile)
    if required is None or held is None:
        return 0
    return max(-1, min(1, required - held))
