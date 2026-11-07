"""Session tokens, cookie helpers and upload type sniffing.

The cookie carries a 256-bit random token; the database stores only its sha256. A database leak
must not yield live sessions (AD-010).
"""

import hashlib
import secrets
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from typing import BinaryIO, Literal

from fastapi import Response

from app.core.config import Settings

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DOCX_MAIN_CONTENT_TYPE = b"wordprocessingml.document"

_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK\x03\x04"
_TEXT_CONTROLS = frozenset({0x09, 0x0A, 0x0D})

SniffedKind = Literal["pdf", "zip", "text", "unknown"]


def new_session_token() -> str:
    """256 bits, URL-safe: no `+` / `/` surprises inside a cookie."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        samesite="Lax",
        secure=settings.cookie_secure,
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        samesite="Lax",
        secure=settings.cookie_secure,
    )


def sanitise_filename(filename: str | None) -> str:
    """Display only. The stored filename is a UUID; this never builds a path."""
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    name = "".join(char for char in name if char.isprintable())
    return (name or "upload")[:255]


@dataclass(frozen=True)
class DetectedDocument:
    extension: str
    mime: str


def sniff_magic(lead: bytes) -> SniffedKind:
    """Classify by the first bytes only. DOCX still needs its archive contents checked."""
    if lead.startswith(_PDF_MAGIC):
        return "pdf"
    if lead.startswith(_ZIP_MAGIC):
        return "zip"
    if not lead:
        return "unknown"
    if any(byte == 0 for byte in lead):
        return "unknown"
    if any(byte < 0x20 and byte not in _TEXT_CONTROLS for byte in lead):
        return "unknown"
    return "text"


def is_docx(stream: BinaryIO) -> bool:
    """A ZIP is only a DOCX when its OOXML content type says so."""
    try:
        with zipfile.ZipFile(stream) as archive:
            if "[Content_Types].xml" not in archive.namelist():
                return False
            content_types = archive.read("[Content_Types].xml")
    except (zipfile.BadZipFile, KeyError, OSError):
        return False
    return DOCX_MAIN_CONTENT_TYPE in content_types


def detect_document(
    *,
    lead: bytes,
    has_nul: bool,
    size: int,
    filename: str,
    zip_is_docx: Callable[[], bool],
) -> DetectedDocument | None:
    """Return the type to store, or None when the bytes are not an accepted format."""
    if size == 0:
        return None

    kind = sniff_magic(lead)
    if kind == "pdf":
        return DetectedDocument(extension=".pdf", mime="application/pdf")
    if kind == "zip":
        return DetectedDocument(extension=".docx", mime=DOCX_MIME) if zip_is_docx() else None
    if kind == "text" and not has_nul:
        if filename.lower().endswith(".md"):
            return DetectedDocument(extension=".md", mime="text/markdown")
        return DetectedDocument(extension=".txt", mime="text/plain")
    return None
