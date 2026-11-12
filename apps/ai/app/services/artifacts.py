"""Write per-job artefacts once, with their sha256. The content lives here, not in the rows."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class WrittenArtifact:
    kind: str
    path: str
    sha256: str


class ArtifactWriter:
    def __init__(self, root: Path) -> None:
        self._root = root

    def write(
        self, job_id: UUID, *, kind: str, name: str, attempt: int, payload: dict[str, Any]
    ) -> WrittenArtifact:
        folder = self._root / str(job_id)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{name}.attempt{attempt}.json"

        body = json.dumps(payload, default=str).encode("utf-8")
        digest = hashlib.sha256(body).hexdigest()

        if target.exists():
            # Written once: an existing artefact keeps its bytes and its hash.
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
        else:
            temp = target.with_suffix(".tmp")
            with temp.open("wb") as handle:
                handle.write(body)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, target)

        return WrittenArtifact(
            kind=kind,
            path=target.relative_to(self._root.parent).as_posix(),
            sha256=digest,
        )
