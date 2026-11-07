"""Session token handling.

The cookie carries a 256-bit random token; the database stores only its sha256. A database leak
must not yield live sessions (AD-010).
"""

import hashlib
import secrets


def new_session_token() -> str:
    """256 bits, URL-safe: no `+` / `/` surprises inside a cookie."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
