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
