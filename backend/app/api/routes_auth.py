from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, SecretStr

from app.accounts import COOKIE, SESSION_SECONDS, end_session, session_user, start_session
from app.api.deps import AppSettings, DbSession

router = APIRouter(prefix="/api/auth", tags=["account"])


class SignIn(BaseModel):
    access_key: SecretStr = Field(min_length=1, max_length=128)


class SessionStatus(BaseModel):
    mode: str
    account_id: str | None = None


@router.get("/session", response_model=SessionStatus)
def current_session(request: Request, settings: AppSettings, db: DbSession) -> SessionStatus:
    user = session_user(db, request.cookies.get(COOKIE)) if settings.auth_mode == "session" else None
    return SessionStatus(mode=settings.auth_mode, account_id=user.id if user else None)


@router.post("/sign-in", response_model=SessionStatus)
def sign_in(payload: SignIn, request: Request, response: Response, settings: AppSettings, db: DbSession) -> SessionStatus:
    if settings.auth_mode != "session":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account sign-in is disabled.")
    token = start_session(db, payload.access_key.get_secret_value(), request.cookies.get(COOKIE))
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This access key is invalid.")
    user = session_user(db, token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This access key is invalid.")
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, secure=True, httponly=True, samesite="strict")
    return SessionStatus(mode="session", account_id=user.id)


@router.post("/sign-out", status_code=204)
def sign_out(request: Request, settings: AppSettings, db: DbSession) -> Response:
    if settings.auth_mode == "session":
        end_session(db, request.cookies.get(COOKIE))
        db.commit()
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
    return response
