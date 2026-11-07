"""Local-disk storage: `<root>/uploads/{session_id}/{uuid}{ext}`.

Writes are atomic: bytes go to a `.part` file in the same directory, are fsynced, then
`os.replace()` into place. A rejected or crashed upload leaves no half-written document.
"""

import asyncio
import hashlib
import os
import shutil
import uuid
from collections.abc import AsyncIterator
from contextlib import AbstractContextManager
from pathlib import Path
from typing import BinaryIO

from app.storage.base import StagedFile, UploadTooLargeError


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _resolve(self, relative_path: str) -> Path:
        root = self._root.resolve()
        candidate = (root / relative_path).resolve()
        if candidate != root and root not in candidate.parents:
            raise ValueError("path escapes the storage root")
        return candidate

    async def stage(
        self,
        *,
        session_id: uuid.UUID,
        chunks: AsyncIterator[bytes],
        max_bytes: int,
    ) -> StagedFile:
        session_dir = self._resolve(f"uploads/{session_id}")
        session_dir.mkdir(parents=True, exist_ok=True)

        temp = session_dir / f".{uuid.uuid4().hex}.part"
        digest = hashlib.sha256()
        size = 0

        try:
            with temp.open("xb") as handle:
                async for chunk in chunks:
                    if not chunk:
                        continue
                    size += len(chunk)
                    if size > max_bytes:
                        raise UploadTooLargeError
                    digest.update(chunk)
                    handle.write(chunk)
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise

        return StagedFile(
            handle=temp.relative_to(self._root.resolve()).as_posix(),
            size_bytes=size,
            sha256=digest.hexdigest(),
        )

    def open_staged(self, staged: StagedFile) -> AbstractContextManager[BinaryIO]:
        return self._resolve(staged.handle).open("rb")

    async def commit(
        self,
        staged: StagedFile,
        *,
        session_id: uuid.UUID,
        document_id: uuid.UUID,
        extension: str,
    ) -> str:
        target = self._resolve(f"uploads/{session_id}/{document_id}{extension}")
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(self._resolve(staged.handle), target)
        return target.relative_to(self._root.resolve()).as_posix()

    async def discard(self, staged: StagedFile) -> None:
        self._resolve(staged.handle).unlink(missing_ok=True)

    async def delete(self, relative_path: str) -> None:
        self._resolve(relative_path).unlink(missing_ok=True)

    async def delete_session(self, session_id: uuid.UUID) -> None:
        session_dir = self._resolve(f"uploads/{session_id}")
        if not session_dir.exists():
            return
        await asyncio.to_thread(shutil.rmtree, session_dir)
