"""T-031: free text → canonical skill. Exact, alias, normalised — and never invented."""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.seed import build_catalog
from app.db.session import async_session_factory
from app.matching.canonicalise import Canonicaliser, CatalogueError, load_canonicaliser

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
