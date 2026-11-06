"""Proves the ai migration creates `llm_calls` with the DATA_MODEL §2 columns/indexes, and that its
Alembic version table is namespaced (the api service shares this database)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

EXPECTED_COLUMNS = {
    "id",
    "job_id",
    "task_id",
    "step",
    "role",
    "provider",
    "model",
    "input_tokens",
    "output_tokens",
    "cost_usd",
    "latency_ms",
    "ok",
    "error",
    "created_at",
}

REQUIRED_INDEXES = {
    "ix_llm_calls_job_id",
    "ix_llm_calls_created_at",
    "ix_llm_calls_role_model",
}


async def _fetch_all(query: str) -> list[tuple[object, ...]]:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text(query))
            return [tuple(row) for row in result.all()]
    finally:
        await engine.dispose()


async def test_llm_calls_has_the_documented_columns(migrated_schema: None) -> None:
    rows = await _fetch_all(
        "select column_name from information_schema.columns "
        "where table_schema = 'public' and table_name = 'llm_calls'"
    )

    assert {str(row[0]) for row in rows} == EXPECTED_COLUMNS


async def test_llm_calls_has_the_documented_indexes(migrated_schema: None) -> None:
    rows = await _fetch_all(
        "select indexname from pg_indexes where schemaname = 'public' and tablename = 'llm_calls'"
    )

    assert REQUIRED_INDEXES <= {str(row[0]) for row in rows}


async def test_ai_version_table_is_namespaced(migrated_schema: None) -> None:
    rows = await _fetch_all(
        "select table_name from information_schema.tables "
        "where table_schema = 'public' and table_name like 'alembic_version%'"
    )
    names = {str(row[0]) for row in rows}

    assert "alembic_version_ai" in names
