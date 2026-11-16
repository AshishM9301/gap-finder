"""Free text → a canonical catalogue skill, without a model and without a vector.

Three steps, in this order and no others:

1. **exact** — the text is the canonical name (`postgresql`);
2. **alias** — the text is one of the catalogue's aliases (`psql` → `postgresql`), and the alias
   that did it is recorded so the row can say *why*;
3. **normalised** — case, punctuation and a trailing version are folded away
   (`PostgreSQL 16` → `postgresql`).

A text that misses all three is `None`. It is never guessed into a skill: an unmapped requirement is
a question, not a gap.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.models import SkillCatalog

MatchKind = Literal["exact", "alias", "normalised"]

_SPACES = re.compile(r"\s+")
#: A trailing version is separated from the name by **a space or a hyphen**. The hyphen matters
#: because the catalogue's canonical names are hyphenated (`owasp-top-10`) while people write them
#: with spaces ("OWASP Top 10"); both spellings must fold to the same key (T-043b).
_TRAILING_VERSION = re.compile(r"[\s-]+v?\d+(?:\.\d+)*$")
_PUNCTUATION = (".", "-", "_", "/", "\\", ",", ":", ";", "(", ")", "[", "]", "{", "}")


class CatalogueError(RuntimeError):
    """The catalogue contradicts itself. A data bug, never a user error."""


@dataclass(frozen=True)
class CanonicalHit:
    skill: str
    display_name: str
    matched_by: MatchKind
    alias: str | None = None


def normalise(text: str) -> str:
    """Lowercase, fold conjunctions and punctuation, collapse whitespace."""
    lowered = text.strip().lower().replace("&", " and ")
    for mark in _PUNCTUATION:
        lowered = lowered.replace(mark, " ")
    return _SPACES.sub(" ", lowered).strip()


def fold_version(text: str) -> str:
    """`postgresql 16` → `postgresql`, `python 3.11` → `python`, `owasp-top-10` → `owasp-top`.

    Narrow on purpose: the version must be a **separate trailing token**, so `s3`, `ec2`, `k8s`,
    `oauth2` and `c++` are never mistaken for a name plus a version.

    The separator may be a space **or a hyphen** (T-043b). The catalogue's canonical names are
    hyphenated, so without this `owasp-top-10` keyed as `owasp top 10` while its spaced spelling
    keyed as `owasp top` — the same skill, two keys, one of them unreachable. A canonical whose
    real last token is a number (`route-53`) loses it too; its own key and its aliases still meet,
    and a catalogue that ever gave two skills the same folded key is refused with `CatalogueError`.
    """
    return _TRAILING_VERSION.sub("", text).strip()


def _key(text: str) -> str:
    """Fold a trailing version from the **raw** text, then normalise what is left.

    The order is the whole point: `normalise()` flattens punctuation, so running the version fold
    after it would turn `python 3.11` into `python 3 11` and strip only the `11`, leaving a stray
    `3`. Folding first keeps `3.11` as one token and removes it whole — which is also how the
    catalogue's own `python 3` alias folds, so the two meet on the same key.

    The fold accepts a hyphen before the number as well as a space, so a hyphenated canonical and
    its spaced spelling (`owasp-top-10` / "OWASP Top 10") land on one key instead of two.
    """
    return normalise(fold_version(text))


class Canonicaliser:
    """An immutable index over catalogue rows.

    Build it from `build_catalog()` rows (or any mapping with `skill`, `display_name`, `aliases`).
    Rows are processed in sorted skill order, so the index — and every lookup — is deterministic.
    """

    def __init__(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self._canonical: dict[str, tuple[str, str]] = {}
        self._alias_exact: dict[str, tuple[str, str, str]] = {}
        self._alias_folded: dict[str, tuple[str, str, str]] = {}

        ordered = sorted(rows, key=lambda row: str(row["skill"]))
        for row in ordered:
            skill = str(row["skill"])
            display = str(row["display_name"])
            if skill in self._canonical:
                raise CatalogueError(f"duplicate canonical skill: {skill}")
            self._canonical[skill] = (skill, display)

            for alias in row.get("aliases") or []:
                text = str(alias)
                exact = text.strip().lower()
                if exact in self._alias_exact:
                    owner = self._alias_exact[exact][0]
                    if owner != skill:
                        raise CatalogueError(f"alias '{text}' is claimed twice")
                self._alias_exact[exact] = (skill, display, text)

                folded = _key(text)
                if folded and folded not in self._alias_folded:
                    self._alias_folded[folded] = (skill, display, text)
                elif folded and self._alias_folded[folded][0] != skill:
                    raise CatalogueError(f"alias '{text}' folds onto another skill's alias")

        self._canonical_by_key: dict[str, tuple[str, str]] = {}
        for skill, display in self._canonical.values():
            key = _key(skill)
            if key in self._canonical_by_key:
                raise CatalogueError(f"canonical names collide after normalisation: {skill}")
            self._canonical_by_key[key] = (skill, display)

        for alias, (skill, _, text) in self._alias_exact.items():
            owner = self._canonical.get(alias)
            if owner is not None and owner[0] != skill:
                raise CatalogueError(f"alias '{text}' shadows the skill {alias}")

        for key, (skill, _, text) in self._alias_folded.items():
            owner = self._canonical_by_key.get(key)
            if owner is not None and owner[0] != skill:
                raise CatalogueError(f"alias '{text}' shadows the skill {owner[0]}")

        self.row_count = len(self._canonical)

    def canonicalise(self, text: str) -> CanonicalHit | None:
        cleaned = text.strip()
        if not cleaned:
            return None

        exact = cleaned.lower()
        if exact in self._canonical:
            skill, display = self._canonical[exact]
            return CanonicalHit(skill, display, "exact")

        if exact in self._alias_exact:
            skill, display, alias = self._alias_exact[exact]
            return CanonicalHit(skill, display, "alias", alias)

        key = _key(cleaned)
        if not key:
            return None
        if key in self._canonical_by_key:
            skill, display = self._canonical_by_key[key]
            return CanonicalHit(skill, display, "normalised")
        if key in self._alias_folded:
            skill, display, alias = self._alias_folded[key]
            return CanonicalHit(skill, display, "normalised", alias)
        return None


async def load_canonicaliser(db: AsyncSession) -> Canonicaliser:
    """Read the catalogue from the AI-owned table (T-030). Read-only; no model call."""
    rows = await db.execute(
        select(
            SkillCatalog.skill,
            SkillCatalog.display_name,
            SkillCatalog.aliases,
        ).order_by(SkillCatalog.skill)
    )
    return Canonicaliser(
        [
            {"skill": skill, "display_name": display, "aliases": aliases}
            for skill, display, aliases in rows
        ]
    )
