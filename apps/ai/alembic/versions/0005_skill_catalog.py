"""skill_catalog: the alias-rich catalogue the matcher and the learning plan read (T-030)

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "skill_catalog",
        sa.Column("skill", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("aliases", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("importance", sa.Float(), server_default="0.5", nullable=False),
        sa.Column(
            "certs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column(
            "courses",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("prereqs", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("source", sa.String(length=16), server_default="catalog", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("source in ('catalog', 'agent')", name="ck_skill_catalog_source"),
        sa.CheckConstraint(
            "importance >= 0 and importance <= 1", name="ck_skill_catalog_importance"
        ),
        sa.PrimaryKeyConstraint("skill"),
    )
    op.create_index("ix_skill_catalog_category", "skill_catalog", ["category"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_skill_catalog_category", table_name="skill_catalog")
    op.drop_table("skill_catalog")
