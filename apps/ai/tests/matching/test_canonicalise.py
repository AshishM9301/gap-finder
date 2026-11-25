"""T-031: free text → canonical skill. Exact, alias, normalised — and never invented."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from langchain_core.documents import Document
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.certs import catalogue_cert_terms
from app.catalog.seed import build_catalog
from app.chains.support import pages_from_documents
from app.db.session import async_session_factory
from app.matching.canonicalise import (
    Canonicaliser,
    CatalogueError,
    ScanError,
    load_canonicaliser,
    profile_from_scan,
    scan_document,
    search_key,
)
from app.matching.models import ScanResult

FIXTURES = Path(__file__).parent / "fixtures"
CV = (FIXTURES / "cv.txt").read_text(encoding="utf-8")

ROWS = [
    {
        "skill": "postgresql",
        "display_name": "PostgreSQL",
        "aliases": ["postgres", "psql"],
    },
    {
        "skill": "kubernetes",
        "display_name": "Kubernetes",
        "aliases": ["k8s", "kube"],
    },
    {
        "skill": "amar",
        "display_name": "Amar",
        "aliases": ["amar two"],
    },
]


@pytest.fixture
def canonicaliser() -> Canonicaliser:
    return Canonicaliser(ROWS)


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


def test_exact(canonicaliser: Canonicaliser) -> None:
    hit = canonicaliser.canonicalise("postgresql")

    assert hit is not None
    assert hit.skill == "postgresql"
    assert hit.matched_by == "exact"
    assert hit.alias is None


def test_alias_records_which_alias(canonicaliser: Canonicaliser) -> None:
    hit = canonicaliser.canonicalise("psql")

    assert hit is not None
    assert hit.skill == "postgresql"
    assert hit.matched_by == "alias"
    assert hit.alias == "psql"


def test_normalised_case(canonicaliser: Canonicaliser) -> None:
    hit = canonicaliser.canonicalise("PostgreSQL")

    assert hit is not None
    assert hit.skill == "postgresql"
    assert hit.matched_by == "exact"


def test_normalised_version(canonicaliser: Canonicaliser) -> None:
    for text in ("PostgreSQL 16", "postgresql v15", "Postgres 16"):
        hit = canonicaliser.canonicalise(text)
        assert hit is not None, text
        assert hit.skill == "postgresql", text


def test_the_dotted_version_folds() -> None:
    """The rework's defect: `python 3.11` kept a stray `3` because the fold ran after normalise."""
    real = Canonicaliser(build_catalog())

    for text, skill in (
        ("python 3.11", "python"),
        ("Python 3.9", "python"),
        ("python 3.12", "python"),
        ("django 4.2", "django"),
        ("Django 4.2", "django"),
        ("spring boot 2.7", "spring-boot"),
        ("kubernetes 1.29", "kubernetes"),
        ("go 1.21", "go"),
        ("rust 1.75", "rust"),
        ("terraform 1.5", "terraform"),
    ):
        hit = real.canonicalise(text)
        assert hit is not None, text
        assert hit.skill == skill, (text, hit.skill)
        assert hit.matched_by == "normalised", text


def test_the_free_text_and_the_alias_meet_on_one_key() -> None:
    """The real proof: `python 3` (an alias) and `python 3.11` (free text) fold to the same key."""
    from app.matching.canonicalise import _key

    real = Canonicaliser(build_catalog())

    assert _key("python 3") == _key("python 3.11") == "python"
    assert real.canonicalise("python 3").skill == real.canonicalise("python 3.11").skill == "python"


def test_the_version_fold_stays_narrow() -> None:
    """A digit inside a word is not a version."""
    from app.matching.canonicalise import _key

    real = Canonicaliser(build_catalog())

    assert _key("s3") == "s3"
    assert _key("ec2") == "ec2"
    assert _key("oauth2") == "oauth2"
    assert _key("k8s") == "k8s"
    assert _key("c++") == "c++"
    assert real.canonicalise("c++").skill == "cpp"
    assert real.canonicalise("s3").skill == "s3"
    assert real.canonicalise("ec2").skill == "ec2"
    assert real.canonicalise("k8s").skill == "kubernetes"
    assert real.canonicalise("oauth2").skill == "oauth2"


def test_the_search_key_is_the_resolvers_own_fold() -> None:
    """T-065: the matcher searches the JD's wording by this key, not by a rule of its own."""
    from app.matching.canonicalise import _key

    assert search_key("K8s") == search_key("k8s") == "k8s"
    assert search_key("PostgreSQL 16") == "postgresql"
    assert search_key("OWASP Top 10") == "owasp top"
    assert search_key("  ") == ""
    for text in ("K8s", "PostgreSQL 16", "OWASP Top 10", "Node.js"):
        assert search_key(text) == _key(text)


# --- T-043b: a hyphenated canonical and its spaced spelling must meet ---------------------------


def test_a_hyphenated_canonical_and_its_spaced_spelling_share_one_key() -> None:
    """T-043b defect 2: the fold must agree with itself, or a canonical name is unreachable.

    The version fold runs on the raw text, so a hyphen before the number is a separator too:
    `owasp-top-10` and "OWASP Top 10" fold to one key instead of two.
    """
    from app.matching.canonicalise import _key

    real = Canonicaliser(build_catalog())
    for skill in ("owasp-top-10", "route-53", "sql-server", "amazon-web-services", "ci-cd"):
        spaced = skill.replace("-", " ")
        assert _key(skill) == _key(spaced), skill
        assert real.canonicalise(spaced).skill == skill, skill
        assert real.canonicalise(spaced.upper()).skill == skill, skill

    assert _key("owasp-top-10") == _key("OWASP Top 10") == "owasp top"


def test_owasp_top_10_resolves_in_every_spelling() -> None:
    real = Canonicaliser(build_catalog())

    for text in ("OWASP Top 10", "OWASP top-10", "owasp top 10", "owasp-top-10"):
        hit = real.canonicalise(text)
        assert hit is not None, text
        assert hit.skill == "owasp-top-10", text

    # The catalogue's alias spellings keep working.
    assert real.canonicalise("OWASP").skill == "owasp-top-10"
    assert real.canonicalise("OWASP Top Ten").skill == "owasp-top-10"


def test_the_managers_name_plus_version_sweep_resolves() -> None:
    """The manager's table (2026-11-13): every name+version pair must land on its skill."""
    real = Canonicaliser(build_catalog())

    sweep = {
        "Python 3.11": "python",
        "Python 3.9": "python",
        "python 3.12": "python",
        "Django 4.2": "django",
        "Spring Boot 2.7": "spring-boot",
        "Kubernetes 1.29": "kubernetes",
        "Go 1.21": "go",
        "Rust 1.75": "rust",
        "Terraform 1.5": "terraform",
        "Node 18": "nodejs",
        "Node.js 20": "nodejs",
        "Node 20": "nodejs",
        ".NET 8": "dotnet",
        "Java 17": "java",
        "Java 21": "java",
        "React 18": "react",
        "Vue 3": "vue",
        "PostgreSQL 16": "postgresql",
    }

    misses = {
        text: real.canonicalise(text) for text, _ in sweep.items() if not real.canonicalise(text)
    }
    assert not misses, f"unmapped: {sorted(misses)}"

    for text, skill in sweep.items():
        hit = real.canonicalise(text)
        assert hit is not None and hit.skill == skill, (text, hit)


def test_normalised_punctuation(canonicaliser: Canonicaliser) -> None:
    hit = canonicaliser.canonicalise("PostgreSQL.")

    assert hit is not None
    assert hit.skill == "postgresql"


def test_a_catalogue_that_contradicts_itself_is_refused() -> None:
    with pytest.raises(CatalogueError):
        Canonicaliser(
            [
                {
                    "skill": "postgresql",
                    "display_name": "PostgreSQL",
                    "aliases": ["postgres"],
                },
                {"skill": "postgres", "display_name": "Postgres", "aliases": ["pgsql"]},
            ]
        )


def test_an_unknown_text_is_not_invented(canonicaliser: Canonicaliser) -> None:
    assert canonicaliser.canonicalise("COBOL Basket Weaving 9000") is None
    assert canonicaliser.canonicalise("   ") is None


def test_the_real_catalogue_resolves_the_alias_promises() -> None:
    real = Canonicaliser(build_catalog())

    assert real.canonicalise("psql").skill == "postgresql"  # type: ignore[union-attr]
    assert real.canonicalise("k8s").skill == "kubernetes"  # type: ignore[union-attr]
    assert real.canonicalise("aws").skill == "amazon-web-services"  # type: ignore[union-attr]
    assert real.canonicalise("PostgreSQL 16").skill == "postgresql"  # type: ignore[union-attr]
    # T-030c added the row, so Node.js is a skill now; an unknown word still is not.
    assert real.canonicalise("nodejs").skill == "nodejs"  # type: ignore[union-attr]
    assert real.canonicalise("COBOL") is None


async def test_the_catalogue_can_be_loaded_from_the_table(
    db: AsyncSession, migrated_schema: None
) -> None:
    from app.catalog.seed import seed_catalog

    await seed_catalog(db)
    canonicaliser = await load_canonicaliser(db)

    hit = canonicaliser.canonicalise("psql")
    assert hit is not None
    assert hit.skill == "postgresql"
    assert canonicaliser.row_count == len(build_catalog())


# --- T-064: the deterministic scan -------------------------------------------------------------


def _scan(text: str = CV, *, suppress_issuer_skills: bool = False) -> ScanResult:
    pages, full_text = pages_from_documents(
        [Document(page_content=text, metadata={"source": "cv.txt", "page": 1})]
    )
    rows = build_catalog()
    return scan_document(
        full_text,
        Canonicaliser(rows),
        pages=pages,
        certificates=catalogue_cert_terms(rows),
        suppress_issuer_skills=suppress_issuer_skills,
    )


def _canonicals(scan: ScanResult) -> set[str]:
    return {skill.canonical for skill in scan.skills}


def test_the_scan_returns_the_skills_the_cv_evidences_with_exact_spans() -> None:
    scan = _scan()

    assert {
        "python",
        "fastapi",
        "postgresql",
        "docker",
        "terraform",
        "kafka",
        "kubernetes",
        "ci-cd",
        "github-actions",
    } <= _canonicals(scan)

    for skill in scan.skills:
        # The span is the text that produced the skill: not a name, the document's own slice.
        assert CV[skill.evidence.char_start : skill.evidence.char_end] == skill.term
        assert Canonicaliser(build_catalog()).canonicalise(skill.term).skill == skill.canonical


def test_every_scanned_item_locates_in_the_document() -> None:
    """The no-invention property: nothing is in the output that is not in `full_text`."""
    scan = _scan()

    items = list(scan.skills) + list(scan.certifications)
    if scan.years is not None:
        items.append(scan.years)
    for item in items:
        assert CV[item.evidence.char_start : item.evidence.char_end] == item.term
    if scan.level_evidence is not None:
        assert CV[scan.level_evidence.char_start : scan.level_evidence.char_end] == scan.level_term


def test_the_scan_is_deterministic() -> None:
    first = _scan()
    second = _scan()

    assert first.model_dump_json() == second.model_dump_json()


def test_the_scan_finds_a_skill_the_model_missed_through_the_alias_table() -> None:
    """The CV says `K8s`; the catalogue knows the alias. A skipped mention is not the limit."""
    scan = _scan()

    kubernetes = next(skill for skill in scan.skills if skill.canonical == "kubernetes")
    assert kubernetes.term == "K8s"
    assert kubernetes.matched_by == "alias"
    assert kubernetes.alias == "k8s"
    # ...and it is the first mention, not the one inside the certification's name.
    assert CV.find("Kubernetes") > kubernetes.evidence.char_end


def test_the_scan_does_not_invent_a_skill_from_an_unknown_term() -> None:
    scan = _scan()

    assert "COBOL Basket Weaving 9000" in CV
    assert not {"cobol", "basket-weaving"} & _canonicals(scan)
    assert _scan("Nothing here but words.").skills == []


def test_a_skill_inside_a_longer_word_is_not_a_match() -> None:
    """The narrow version fold is the reason: `s3` must not fire inside `s3bucket`."""
    assert _scan("We moved an s3bucket while going home.").skills == []


def test_a_skill_listed_twice_keeps_the_first_span() -> None:
    scan = _scan("Python and PostgreSQL. Later, Python 3.12 again.")

    python = next(skill for skill in scan.skills if skill.canonical == "python")
    assert python.term == "Python"
    assert python.evidence.char_start == 0


def test_the_certification_vocabulary_is_unique_and_sorted() -> None:
    terms = catalogue_cert_terms(build_catalog())
    names = [term["name"] for term in terms]

    assert names == sorted(names)
    assert len(names) == len(set(names))
    assert "Certified Kubernetes Administrator (CKA)" in names


def test_the_scan_finds_a_certification_and_the_span_that_states_it() -> None:
    scan = _scan()

    cert = next(
        item
        for item in scan.certifications
        if item.name == "Certified Kubernetes Administrator (CKA)"
    )
    assert cert.issuer == "Linux Foundation / CNCF"
    # The CV writes `..., 2023`: the span carries the date, not only the name (T-075).
    assert cert.term == "Certified Kubernetes Administrator (CKA), 2023"
    assert CV[cert.evidence.char_start : cert.evidence.char_end] == cert.term


@pytest.mark.parametrize(
    ("text", "term", "year"),
    [
        ("CompTIA Security+ (2024).", "CompTIA Security+ (2024)", "2024"),
        ("CompTIA Security+ (Issued 2024).", "CompTIA Security+ (Issued 2024)", "2024"),
        ("CompTIA Security+ (Jan 2024).", "CompTIA Security+ (Jan 2024)", "2024"),
        ("CompTIA Security+ in 2019.", "CompTIA Security+ in 2019", "2019"),
        ("CompTIA Security+ since 2019.", "CompTIA Security+ since 2019", "2019"),
        ("CompTIA Security+ issued 2019.", "CompTIA Security+ issued 2019", "2019"),
        ("CompTIA Security+ certified in 2024.", "CompTIA Security+ certified in 2024", "2024"),
        ("CompTIA Security+ - 2019.", "CompTIA Security+ - 2019", "2019"),
        ("CompTIA Security+ \u2013 2019.", "CompTIA Security+ \u2013 2019", "2019"),
        ("CompTIA Security+ \u2014 2019.", "CompTIA Security+ \u2014 2019", "2019"),
        ("CompTIA Security+, 2023.", "CompTIA Security+, 2023", "2023"),
    ],
)
def test_a_certifications_span_carries_the_date_the_document_states(
    text: str, term: str, year: str
) -> None:
    """T-075: `freshness` reads the evidence for a year, so the year must be **in** the span."""
    cert = _scan(text).certifications[0]

    assert cert.term == term
    assert cert.name in cert.term
    assert year in cert.term
    # The span is still the document's own slice, character for character.
    assert text[cert.evidence.char_start : cert.evidence.char_end] == term


def test_a_certification_without_a_date_keeps_the_name_only_span() -> None:
    """An undated certification cannot be proven current; the check must keep meaning something."""
    cert = _scan("CompTIA Security+.").certifications[0]

    assert cert.term == "CompTIA Security+"


def test_a_dash_followed_by_words_is_not_a_date() -> None:
    """A dash next to the name is only a date when the year follows it, and nothing else does."""
    cert = _scan("CompTIA Security+ - a course I took.").certifications[0]

    assert cert.term == "CompTIA Security+"


def test_a_date_inside_the_certifications_own_bracket_does_not_leave_it_open() -> None:
    """T-075 rework: `(AZ-104, 2023)` — the comma date sits inside the name's bracket."""
    text = "Microsoft Certified: Azure Administrator Associate (AZ-104, 2023)"
    cert = _scan(text).certifications[0]

    assert cert.name == "Microsoft Certified: Azure Administrator Associate (AZ-104)"
    assert cert.term == "Microsoft Certified: Azure Administrator Associate (AZ-104, 2023)"
    assert text[cert.evidence.char_start : cert.evidence.char_end] == cert.term
    # The bracket the span opened is closed inside the span, not left dangling.
    assert cert.term.count("(") == cert.term.count(")")


def test_a_certifications_span_does_not_swallow_an_expiry() -> None:
    """The check reads the **last** year: an expiry carried into the span would look like a date."""
    assert _scan("CompTIA Security+ (2024 - 2027).").certifications[0].term == "CompTIA Security+"
    assert _scan("CompTIA Security+ (expires 2027).").certifications[0].term == "CompTIA Security+"


def test_a_date_in_the_next_sentence_is_not_part_of_the_span() -> None:
    text = "CompTIA Security+.\n\nIn 2024 I moved to another team."
    cert = _scan(text).certifications[0]

    assert cert.term == "CompTIA Security+"


def test_a_bare_technology_name_is_a_skill_not_a_certification() -> None:
    """`GitHub Actions` is a catalogue cert *and* a skill: a mention proves use, not a badge."""
    scan = _scan()

    assert "github-actions" in _canonicals(scan)
    assert not any(cert.name == "GitHub Actions" for cert in scan.certifications)


#: The catalogue certifications whose issuer canonicalises to a skill, **and** whose own name spells
#: that issuer (measured from the catalogue). A bare `GitHub Actions` is a skill, not a
#: certification, and `SnowPro Core Certification` does not spell its issuer `Snowflake`, so neither
#: has an issuer phrase inside a certification span to suppress.
_ISSUER_SKILL_CERTS = [
    ("AWS Certified Cloud Practitioner", "amazon-web-services"),
    ("AWS Certified Machine Learning - Specialty", "amazon-web-services"),
    ("AWS Certified Solutions Architect - Associate", "amazon-web-services"),
    ("Databricks Certified Data Engineer Associate", "databricks"),
    ("GitHub Foundations", "github"),
    ("Google Cloud Associate Cloud Engineer", "google-cloud-platform"),
    ("MongoDB Associate Developer", "mongodb"),
    ("Oracle Certified Professional: Java SE 17 Developer", "oracle-database"),
    ("Redis Certified Developer", "redis"),
    ("dbt Analytics Engineering Certification", "dbt"),
]


@pytest.mark.parametrize(("name", "skill"), _ISSUER_SKILL_CERTS)
def test_the_issuer_is_only_a_skill_on_the_profile_side(name: str, skill: str) -> None:
    """T-076 rework: the caller decides — a JD's credential name, a CV's evidence, same text."""
    requirement = _scan(f"{name} is required.", suppress_issuer_skills=True)
    profile = _scan(f"Holds the {name}.")

    assert [cert.name for cert in requirement.certifications] == [name]
    assert [cert.name for cert in profile.certifications] == [name]
    # On the requirement side it is the credential's name, not a separate skill.
    assert skill not in _canonicals(requirement)
    # On the profile side the credential is evidence the candidate uses the technology.
    assert skill in _canonicals(profile)


def test_the_profile_keeps_the_issuer_as_evidence_of_the_technology() -> None:
    """The false gap the manager found: a CV that names only the AWS cert must still show AWS."""
    text = "Holds the AWS Certified Solutions Architect - Associate."
    profile = _scan(text)
    aws = next(skill for skill in profile.skills if skill.canonical == "amazon-web-services")
    cert = profile.certifications[0]

    assert text[aws.evidence.char_start : aws.evidence.char_end] == "AWS"
    assert aws.evidence.char_start >= cert.evidence.char_start
    assert aws.evidence.char_end <= cert.evidence.char_end


def test_a_skill_in_the_name_that_is_not_the_issuer_stays() -> None:
    scan = _scan("AWS Certified Machine Learning - Specialty.", suppress_issuer_skills=True)

    assert "amazon-web-services" not in _canonicals(scan)
    assert "machine-learning" in _canonicals(scan)


@pytest.mark.parametrize("suppress", [True, False])
def test_a_technology_named_separately_counts_on_both_sides(suppress: bool) -> None:
    """A JD asking for the technology as well as the cert, and a CV using it, both keep it."""
    text = "AWS Certified Machine Learning - Specialty. Amazon Web Services experience required."
    scan = _scan(text, suppress_issuer_skills=suppress)

    aws = next(skill for skill in scan.skills if skill.canonical == "amazon-web-services")
    # The JD side drops the cert's vendor, so the surviving span is the separate requirement; the
    # profile side keeps the **first** mention as evidence, which is the cert's own name.
    if suppress:
        assert text[aws.evidence.char_start : aws.evidence.char_end] == "Amazon Web Services"
        assert aws.evidence.char_start > text.index("Specialty")
    else:
        assert text[aws.evidence.char_start : aws.evidence.char_end] == "AWS"
        assert aws.evidence.char_start < text.index("Specialty")


@pytest.mark.parametrize("suppress", [True, False])
def test_a_skill_inside_a_certification_whose_issuer_is_not_a_skill_stays(suppress: bool) -> None:
    """A CKA holder knows Kubernetes; the issuer is the Linux Foundation, not a catalogue skill."""
    scan = _scan(
        "Certified Kubernetes Administrator (CKA) in 2019.", suppress_issuer_skills=suppress
    )

    assert "kubernetes" in _canonicals(scan)
    assert [cert.name for cert in scan.certifications] == [
        "Certified Kubernetes Administrator (CKA)"
    ]


@pytest.mark.parametrize("suppress", [True, False])
def test_the_certification_itself_survives_the_issuer_rule(suppress: bool) -> None:
    """Dropping the phantom skill must not drop the credential it came from (T-076)."""
    text = "Engineer with four years of experience.\n\nAWS Certified Machine Learning - Specialty."
    scan = _scan(text, suppress_issuer_skills=suppress)
    profile = profile_from_scan(scan)

    assert [cert.name for cert in scan.certifications] == [
        "AWS Certified Machine Learning - Specialty"
    ]
    assert [cert.name for cert in profile.certifications] == [
        "AWS Certified Machine Learning - Specialty"
    ]
    assert ("amazon-web-services" in _canonicals(scan)) is not suppress


def test_years_resolve_through_number_forms() -> None:
    scan = _scan("Engineer with three years of experience.")

    assert scan.years is not None
    assert scan.years.value == 3
    assert scan.years.term == "three years"


def test_the_largest_stated_experience_is_the_total() -> None:
    scan = _scan("Three years with Python, 8+ years of experience overall.")

    assert scan.years is not None
    assert scan.years.value == 8
    assert scan.years.term == "8+ years"


def test_the_role_level_resolves_through_title_levels() -> None:
    scan = _scan()

    assert scan.level == 4  # "Senior"
    assert scan.level_term == "Senior"
    assert CV[scan.level_evidence.char_start : scan.level_evidence.char_end] == "Senior"
    assert _scan("Principal Engineer at Northwind.").level == 6


def test_the_scan_fills_the_profile_shape() -> None:
    profile = profile_from_scan(_scan())

    # The profile carries resolvable canonical names (T-078), not the catalogue's display
    # spellings — the scan's `term` still holds the document's own words.
    assert {"python", "postgresql", "kubernetes"} <= {skill.name for skill in profile.skills}
    assert profile.years.value == 8
    assert "Certified Kubernetes Administrator (CKA)" in {
        cert.name for cert in profile.certifications
    }
    # A rule cannot tell an employer from a technology: the scan invents no role or degree.
    assert profile.roles == []
    assert profile.education == []


def test_every_profile_skill_name_is_resolvable_by_the_catalogue() -> None:
    """T-078: a display spelling the catalogue cannot resolve must never reach the matcher."""
    text = "Built REST APIs in Node.js. Engineer with five years of experience."
    scan = _scan(text)
    profile = profile_from_scan(scan)
    canonicaliser = Canonicaliser(build_catalog())

    names = {skill.name for skill in profile.skills}
    assert "rest-api" in names  # `display_name` is "REST APIs", which the catalogue cannot resolve
    assert all(canonicaliser.canonicalise(name) is not None for name in names)
    # The term is still the document's own slice, and the span still locates it. Here the scan
    # found the alias `REST`; its display name `REST APIs` is the spelling that cannot resolve.
    scanned = next(item for item in scan.skills if item.canonical == "rest-api")
    assert text[scanned.evidence.char_start : scanned.evidence.char_end] == scanned.term
    assert canonicaliser.canonicalise(scanned.term).skill == "rest-api"


def test_an_acronym_only_certification_keeps_its_label_and_its_span() -> None:
    """T-078 contract: a scan `name` is a catalogue display label; the evidence is the citation."""
    text = "Engineer with four years of experience.\n\nHolds CKA."
    scan = _scan(text)
    profile = profile_from_scan(scan)

    cert = next(item for item in scan.certifications if "Kubernetes Administrator" in item.name)
    assert cert.term == "CKA"
    assert text[cert.evidence.char_start : cert.evidence.char_end] == "CKA"
    # The name is deliberately **not** a quote of the document — the chain's name-in-quote rule
    # applies to chain claims, not to scan labels (module docstring).
    assert cert.name == "Certified Kubernetes Administrator (CKA)"
    assert profile.certifications[0].name == cert.name
    assert profile.certifications[0].evidence == cert.evidence


def test_a_document_without_years_cannot_become_a_profile() -> None:
    with pytest.raises(ScanError):
        profile_from_scan(_scan("Python and Docker, deployed on K8s."))
