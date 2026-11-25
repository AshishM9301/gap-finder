"""Certifications: what the JD names, what the catalogue knows, what the candidate holds.

Only a certification the **JD** names is a requirement — the catalogue carrying one is not enough.
Each entry says `required` or `preferred`, carries the JD's evidence text, and the catalogue's
issuer when the name is known.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.schemas.profile import CandidateProfile
from app.schemas.requirements import Requirements

_NOISE = re.compile(r"[^a-z0-9]+")


def cert_key(name: str) -> str:
    """Casefolded, punctuation and whitespace stripped — how cert names are compared."""
    return _NOISE.sub("", name.casefold())


@dataclass(frozen=True)
class CatalogueCert:
    issuer: str | None
    url: str | None


def catalogue_certs(rows: Sequence[Mapping[str, Any]]) -> dict[str, CatalogueCert]:
    """Every certification the catalogue knows, keyed by `cert_key`."""
    found: dict[str, CatalogueCert] = {}
    for row in rows:
        for cert in row.get("certs") or []:
            name = str(cert.get("name") or "")
            if name:
                found.setdefault(
                    cert_key(name),
                    CatalogueCert(issuer=cert.get("issuer"), url=cert.get("url")),
                )
    return found


def catalogue_cert_terms(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every certification name the catalogue knows, once, sorted by name (T-064).

    `catalogue_certs` keeps the comparison key, not the words: it is built to answer *"is this name
    a cert?"*. A scan over a document has the opposite job — it needs the **terms to look for** — so
    it gets the names themselves. Sorted and de-duplicated, so the vocabulary is deterministic.
    """
    found: dict[str, dict[str, Any]] = {}
    for row in rows:
        for cert in row.get("certs") or []:
            name = str(cert.get("name") or "").strip()
            if name and name not in found:
                found[name] = {"name": name, "issuer": cert.get("issuer"), "url": cert.get("url")}
    return [found[name] for name in sorted(found)]


@dataclass
class CertificationReport:
    entries: list[dict[str, Any]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    #: Credentials the catalogue cannot name, as questions for the report's `unmapped` bucket
    #: (T-077). They are **not** rows in the match table: that bucket partitions skill requirements.
    unmapped: list[dict[str, Any]] = field(default_factory=list)
    #: Questions about credentials we cannot place — named for the user, not just dropped (T-077).
    warnings: list[str] = field(default_factory=list)

    @property
    def held(self) -> set[str]:
        return {cert_key(entry["name"]) for entry in self.entries if entry["held"]}

    @property
    def all_named(self) -> set[str]:
        return {cert_key(entry["name"]) for entry in self.entries}


def find_catalogue_cert(catalogue: Mapping[str, CatalogueCert], key: str) -> CatalogueCert | None:
    """The exact name, else the closest catalogue name that is a prefix of the other.

    A JD often writes "AWS Certified Solutions Architect" for the "- Associate" credential; the
    shortest matching catalogue name wins, so the choice is deterministic.
    """
    if key in catalogue:
        return catalogue[key]
    candidates = sorted(name for name in catalogue if name.startswith(key) or key.startswith(name))
    return catalogue[candidates[0]] if candidates else None


def certification_report(
    *,
    requirements: Requirements,
    profile: CandidateProfile,
    catalogue: Mapping[str, CatalogueCert],
    jd_text: str,
    cv_text: str = "",
) -> CertificationReport:
    """One entry per certification the JD names — required or preferred, held or missing."""
    held_profile = {cert_key(cert.name): cert for cert in profile.certifications}
    report = CertificationReport()
    seen: set[str] = set()

    for requirement in requirements.certifications:
        key = cert_key(requirement.name)
        if key in seen:
            continue
        seen.add(key)

        known = find_catalogue_cert(catalogue, key)
        held_cert = held_profile.get(key)
        evidence = _evidence_text(jd_text, requirement.evidence)
        # A credential the catalogue cannot name is **never** held, even if the document claims it:
        # an unverifiable claim cannot make the gate read "met" (T-077). The conservative direction
        # wins, the factor stays binary, and the question reaches the user as a warning.
        held = known is not None and held_cert is not None
        if known is None:
            report.unmapped.append(
                {"side": "requirement", "text": requirement.name, "evidence": evidence}
            )
            report.warnings.append(
                f"{requirement.name!r} is outside our catalogue, so we can't verify it here; "
                "it is not counted as held."
            )
        report.entries.append(
            {
                "name": requirement.name,
                "issuer": known.issuer if known else None,
                "required": requirement.required,
                "held": held,
                "evidence": evidence,
                "held_evidence": (
                    _evidence_text(cv_text, held_cert.evidence) if held_cert else None
                ),
            }
        )
        if not held:
            report.missing.append(requirement.name)

    return report


def _evidence_text(full_text: str, evidence: Any) -> str:
    start = max(0, int(evidence.char_start))
    end = min(len(full_text), int(evidence.char_end))
    return full_text[start:end]
