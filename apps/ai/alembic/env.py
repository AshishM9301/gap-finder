"""Alembic environment for the ai service.

Both services share one database, so this project must NOT use the default `alembic_version`
table — it would collide with the api service's revision state. `version_table` is namespaced.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

# Register every AI-owned table on `Base.metadata`, including the ones that live outside
# `app/db/models.py` (the catalogue), so autogenerate compares the whole schema.
import app.catalog.models  # noqa: E402,F401
from app.core.config import get_settings
from app.db.models import Base

VERSION_TABLE = "alembic_version_ai"

config = context.config

if config.config_file_name is not None:
    # Keep application loggers alive: Alembic's default (disable_existing_loggers=True) would
    # silently disable `app.*` loggers (and break test log capture) after a migration.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# The URL comes from the environment, never from alembic.ini (no secrets in the file).
config.set_main_option("sqlalchemy.url", get_settings().database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        version_table=VERSION_TABLE,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: object) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        version_table=VERSION_TABLE,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
