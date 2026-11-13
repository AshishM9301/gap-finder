"""Seed the skill catalogue. Idempotent, offline, no model call.

Run it against the stack (the ai image has `app` importable, cwd=/app):

    docker compose exec -T ai python - < scripts/seed_catalog.py

Or from a host shell with the ai service's requirements installed and `apps/ai` on `PYTHONPATH`:

    python scripts/seed_catalog.py
"""

import asyncio

from app.catalog.data import CATEGORIES
from app.catalog.seed import seed_catalog
from app.db.session import async_session_factory


async def main() -> None:
    async with async_session_factory() as session:
        written, total = await seed_catalog(session)

    split = ", ".join(f"{name}={len(skills)}" for name, skills in CATEGORIES.items())
    print(f"skill_catalog: {total} rows ({written} in the data)")
    print(f"per category: {split}")


if __name__ == "__main__":
    asyncio.run(main())
