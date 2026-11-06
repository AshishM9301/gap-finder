"""Shared fixtures.

`migrated_schema` applies the Alembic migrations before the schema test, so the test proves the
migration (not just the models). It also leaves the database at head, which makes a later
`alembic upgrade head` a no-op.
"""

from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command

API_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def migrated_schema() -> None:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    command.upgrade(config, "head")
