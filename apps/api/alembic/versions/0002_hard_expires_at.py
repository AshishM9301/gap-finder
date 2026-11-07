"""sessions.hard_expires_at: the absolute session ceiling (AD-014)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BACKFILL = "UPDATE sessions SET hard_expires_at = created_at + interval '7200 seconds'"


def upgrade() -> None:
    op.add_column(
        "sessions",
        sa.Column("hard_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Existing rows predate the ceiling; give them the default two hours from creation.
    op.execute(BACKFILL + " WHERE hard_expires_at IS NULL")
    op.alter_column("sessions", "hard_expires_at", nullable=False)
    op.create_index("ix_sessions_hard_expires_at", "sessions", ["hard_expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sessions_hard_expires_at", table_name="sessions")
    op.drop_column("sessions", "hard_expires_at")
