"""Shared fixtures.

`migrated_schema` applies the ai service's Alembic migrations (namespaced version table), so the
schema test proves the migration and leaves the database at head.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

AI_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def migrated_schema() -> None:
    config = Config(str(AI_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(AI_ROOT / "alembic"))
    command.upgrade(config, "head")
