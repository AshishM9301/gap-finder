"""scan_diagnostics: the scan's quality as counts, one row per analysis (T-070)

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scan_diagnostics",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("requirements", sa.Integer(), server_default="0", nullable=False),
        sa.Column("catalogue_hits", sa.Integer(), server_default="0", nullable=False),
        sa.Column("matched", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ambiguous", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("unmatched_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "catalogue_hits >= 0 and catalogue_hits <= requirements",
            name="ck_scan_diagnostics_catalogue_hits",
        ),
        sa.CheckConstraint(
            "matched >= 0 and matched <= requirements", name="ck_scan_diagnostics_matched"
        ),
        sa.CheckConstraint(
            "ambiguous >= 0 and ambiguous <= matched", name="ck_scan_diagnostics_ambiguous"
        ),
        sa.CheckConstraint(
            "unmatched_tokens >= 0 and unmatched_tokens <= tokens",
            name="ck_scan_diagnostics_unmatched_tokens",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scan_diagnostics_job_id", "scan_diagnostics", ["job_id"])
    op.create_index("ix_scan_diagnostics_created_at", "scan_diagnostics", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_scan_diagnostics_created_at", table_name="scan_diagnostics")
    op.drop_index("ix_scan_diagnostics_job_id", table_name="scan_diagnostics")
    op.drop_table("scan_diagnostics")
