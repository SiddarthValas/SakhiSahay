from __future__ import annotations

from ipaddress import ip_address
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.accounts import COOKIE, session_user
from app.config import Settings, get_settings
from app.db import models
from app.db.init_db import LOCAL_USER_ID
from app.db.session import get_db

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_current_user(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    x_user_id: Annotated[str | None, Header(alias="X-User-Id")] = None,
) -> models.User:
    if settings.auth_mode == "session":
        user = session_user(db, request.cookies.get(COOKIE))
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to access your account.")
        return user

    testing = settings.app_env == "test"
    if not testing:
        try:
            loopback = ip_address(request.client.host).is_loopback if request.client else False
        except ValueError:
            loopback = False
        if not loopback:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Local demo access is limited to this computer.")
        if x_user_id is not None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "User selection is unavailable in the local demo.")
    user = db.get(models.User, x_user_id or LOCAL_USER_ID)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown user")
    return user


CurrentUser = Annotated[models.User, Depends(get_current_user)]
