from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.storage.local import LocalStorage


@lru_cache
def _local_storage() -> LocalStorage:
    return LocalStorage(Path(get_settings().data_dir))


def get_storage() -> LocalStorage:
    """FastAPI dependency; tests override it with a temporary root."""
    return _local_storage()
