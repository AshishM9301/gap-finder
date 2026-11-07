from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import Session as SessionRow
from app.db.session import get_session
from app.services.session import find_session_by_token


async def current_session(
    request: Request,
    db: AsyncSession = Depends(get_session),
) -> SessionRow:
    """Resolve the cookie to an active session row, or 404 with the error envelope.

    Never creates a session: a GET without a cookie must not create a row.
    """
    token = request.cookies.get(get_settings().session_cookie_name)
    if not token:
        raise AppError("invalid_session", "No session cookie.", 404)

    row = await find_session_by_token(db, token)
    if row is None:
        raise AppError("invalid_session", "Session not found or expired.", 404)
    return row
