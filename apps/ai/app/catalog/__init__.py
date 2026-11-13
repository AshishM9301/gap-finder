"""The skill catalogue: committed data, a validator, and an idempotent upsert.

Import `build_catalog()` to get the rows without touching the database, or `seed_catalog(session)`
to apply them. Nothing here reaches the network or a model.
"""

from app.catalog.data import CATEGORIES, CERTS, COURSES
from app.catalog.models import SkillCatalog
from app.catalog.seed import CatalogError, build_catalog, seed_catalog, validate_catalog

__all__ = [
    "CATEGORIES",
    "CERTS",
    "COURSES",
    "CatalogError",
    "SkillCatalog",
    "build_catalog",
    "seed_catalog",
    "validate_catalog",
]
