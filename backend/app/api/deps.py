from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.accounts import COOKIE, LOCAL_COOKIE, session_user
from app.config import Settings, get_settings
from app.db import models
from app.db.init_db import LOCAL_USER_ID
from app.db.session import get_db

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def extract_session_token(request: Request) -> str | None:
    return request.cookies.get(COOKIE) or request.cookies.get(LOCAL_COOKIE)


def get_optional_current_user(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    x_user_id: Annotated[str | None, Header(alias="X-User-Id")] = None,
) -> models.User | None:
    """Resolve the authenticated user from the session cookie, or None for anonymous visitors.

    In unit tests with APP_ENV=test and AUTH_MODE=local (and no session cookie),
    falls back to the test fixture user so existing domain tests keep working.
    In development and production, anonymous visitors NEVER resolve to any stored account.
    """
    token = extract_session_token(request)
    if token:
        return session_user(db, token)
    if settings.app_env == "test" and settings.auth_mode == "local":
        user = db.get(models.User, x_user_id or LOCAL_USER_ID)
        if user is None and x_user_id is not None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown user")
        return user
    return None


def get_current_user(
    user: Annotated[models.User | None, Depends(get_optional_current_user)],
) -> models.User:
    """Require an authenticated user account for all personal-data endpoints."""
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in to access your personal records.")
    return user


OptionalCurrentUser = Annotated[models.User | None, Depends(get_optional_current_user)]
CurrentUser = Annotated[models.User, Depends(get_current_user)]
