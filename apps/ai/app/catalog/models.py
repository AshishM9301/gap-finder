"""The skill catalogue's ORM model.

The table is AI-owned (`DATA_MODEL.md` §2). It lives here rather than in `app/db/models.py` so the
catalogue stays one importable unit; the table name and columns are exactly the documented ones.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models import Base


class SkillCatalog(Base):
    __tablename__ = "skill_catalog"
    __table_args__ = (
        CheckConstraint("source in ('catalog', 'agent')", name="ck_skill_catalog_source"),
        CheckConstraint("importance >= 0 and importance <= 1", name="ck_skill_catalog_importance"),
    )

    #: canonical, lowercase, hyphenated (`postgresql`, `amazon-web-services`)
    skill: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    category: Mapped[str] = mapped_column(Text, nullable=False)
    importance: Mapped[float] = mapped_column(Float, nullable=False, server_default="0.5")
    certs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    courses: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    prereqs: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="catalog")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
