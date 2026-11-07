"""Proves the migration creates the api-owned tables with the columns/indexes in DATA_MODEL §1."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

TABLE_COLUMNS: dict[str, set[str]] = {
    "sessions": {
        "id",
        "token_hash",
        "owner_id",
        "created_at",
        "last_seen_at",
        "closed_at",
        "delete_after",
        "hard_expires_at",
        "status",
        "deleted_at",
    },
    "documents": {
        "id",
        "session_id",
        "kind",
        "filename",
        "mime",
        "size_bytes",
        "sha256",
        "stored_path",
        "created_at",
    },
    "session_audit": {
        "session_id_hash",
        "created_at",
        "deleted_at",
        "document_count",
        "total_bytes",
        "job_count",
        "tokens_used",
        "cost_usd",
        "duration_ms",
    },
}

REQUIRED_INDEXES = {
    "ix_sessions_token_hash",
    "ix_sessions_delete_after",
    "ix_sessions_status",
    "ix_documents_session_id",
    "ix_documents_sha256",
}


async def _fetch_all(query: str) -> list[tuple[object, ...]]:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text(query))
            return [tuple(row) for row in result.all()]
    finally:
        await engine.dispose()


async def test_api_tables_have_the_documented_columns(migrated_schema: None) -> None:
    rows = await _fetch_all(
        "select table_name, column_name from information_schema.columns "
        "where table_schema = 'public' "
        "and table_name in ('sessions', 'documents', 'session_audit')"
    )

    actual: dict[str, set[str]] = {}
    for table_name, column_name in rows:
        actual.setdefault(str(table_name), set()).add(str(column_name))

    for table_name, expected_columns in TABLE_COLUMNS.items():
        assert actual.get(table_name) == expected_columns


async def test_api_tables_have_the_documented_indexes(migrated_schema: None) -> None:
    rows = await _fetch_all(
        "select indexname, indexdef from pg_indexes where schemaname = 'public'"
    )
    indexes = {str(name): str(ddl) for name, ddl in rows}

    assert REQUIRED_INDEXES <= set(indexes)
    assert "unique" in indexes["ix_sessions_token_hash"].lower()


async def test_documents_cascade_on_session_delete(migrated_schema: None) -> None:
    rows = await _fetch_all(
        "select c.confdeltype from pg_constraint c "
        "join pg_class t on t.oid = c.conrelid "
        "where c.contype = 'f' and t.relname = 'documents'"
    )

    # 'c' = ON DELETE CASCADE. Postgres reports the `char` column as bytes through asyncpg.
    values = []
    for row in rows:
        value = row[0]
        values.append(value.decode() if isinstance(value, bytes) else str(value))
    assert values == ["c"]
