"""T-081 R1: the scan cannot read a sentence. T-066's triage must keep a denied claim out.

A rule sees the word *Terraform* in *"I have never used Terraform"* and would credit the candidate
with a skill they explicitly denied. The golden gate has no ambiguous pair, so it cannot catch this;
these tests probe the live path's scan glue directly, with no provider called at all.
"""

import pytest
from langchain_core.documents import Document

from app.catalog.seed import build_catalog
from app.chains.support import pages_from_documents
from app.matching.canonicalise import Canonicaliser
from app.services.pipeline import _scan_inputs

CATALOGUE = build_catalog()
JD = "We need Python and Terraform."


def _document(text: str, source: str) -> Document:
    return Document(
        page_content=text,
        metadata={
            "source": source,
            "mime": "text/plain",
            "page": 1,
            "char_start": 0,
            "char_end": len(text),
        },
    )


def _scan(cv: str):
    cv_pages, cv_text = pages_from_documents([_document(cv, "cv.txt")])
    jd_pages, jd_text = pages_from_documents([_document(JD, "jd.txt")])
    return _scan_inputs(
        cv_text=cv_text,
        cv_pages=cv_pages,
        jd_text=jd_text,
        jd_pages=jd_pages,
        canonicaliser=Canonicaliser(CATALOGUE),
        catalogue_rows=CATALOGUE,
    )


@pytest.mark.parametrize(
    ("sentence", "trigger"),
    [
        ("I have never used Terraform.", "negation"),
        ("Terraform is my employer.", "employer"),
        ("Terraform (my employer, not the tool).", "negation"),
    ],
)
def test_a_claim_a_rule_cannot_read_is_not_held_and_is_named(sentence: str, trigger: str) -> None:
    profile, _requirements, _level, warnings = _scan(
        f"Python engineer with five years of experience. {sentence}"
    )

    names = {skill.name for skill in profile.skills}
    assert "python" in names
    assert "terraform" not in names
    assert any("'terraform'" in note and f"({trigger})" in note for note in warnings), warnings


def test_an_ordinary_sentence_keeps_the_scan_unchanged() -> None:
    profile, _requirements, _level, warnings = _scan(
        "Python engineer with five years of experience. Built Terraform modules."
    )

    assert {skill.name for skill in profile.skills} >= {"python", "terraform"}
    assert warnings == []
