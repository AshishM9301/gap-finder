"""Storage interface. The service layer talks to this, never to `open()` directly (AD-006b)."""

import uuid
from collections.abc import AsyncIterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import BinaryIO, Protocol


@dataclass(frozen=True)
class StagedFile:
    """An opaque, storage-internal handle to a fully written temporary file."""

    handle: str
    size_bytes: int
    sha256: str


class UploadTooLargeError(Exception):
    """Raised while streaming, before the whole body is accepted."""


class Storage(Protocol):
    async def stage(
        self,
        *,
        session_id: uuid.UUID,
        chunks: AsyncIterator[bytes],
        max_bytes: int,
    ) -> StagedFile: ...

    def open_staged(self, staged: StagedFile) -> AbstractContextManager[BinaryIO]: ...

    async def commit(
        self,
        staged: StagedFile,
        *,
        session_id: uuid.UUID,
        document_id: uuid.UUID,
        extension: str,
    ) -> str: ...

    async def discard(self, staged: StagedFile) -> None: ...

    async def delete(self, relative_path: str) -> None: ...

    async def delete_session(self, session_id: uuid.UUID) -> None:
        """Remove the session's whole folder (documents + `.part` staging files)."""
        ...
