from __future__ import annotations

import logging
import os
import smtplib
import time
from collections import defaultdict, deque
from email.message import EmailMessage

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, SecretStr

from app.accounts import (
    COOKIE,
    LOCAL_COOKIE,
    SESSION_SECONDS,
    authenticate_account,
    change_password,
    complete_password_reset,
    create_password_reset,
    end_session,
    normalize_email,
    register_account,
    session_user,
)
from app.api.deps import AppSettings, CurrentUser, DbSession, extract_session_token

router = APIRouter(prefix="/api/auth", tags=["account"])
log = logging.getLogger("sakhisahay.auth")

# Lightweight in-memory sliding-window rate limiter for auth endpoints.
# Protects against credential stuffing / brute-force attempts without blocking shared Wi-Fi networks.
AUTH_WINDOW_SECONDS = 300
AUTH_MAX_PER_EMAIL_IP = 10
AUTH_MAX_PER_IP = 30
_attempts: dict[str, deque[float]] = defaultdict(deque)


def _reset_rate_limits() -> None:
    _attempts.clear()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(key: str, limit: int) -> None:
    now = time.monotonic()
    q = _attempts[key]
    cutoff = now - AUTH_WINDOW_SECONDS
    while q and q[0] < cutoff:
        q.popleft()
    if len(q) >= limit:
        retry_after = max(1, int(AUTH_WINDOW_SECONDS - (now - q[0])))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many attempts. Please wait a few minutes and try again.",
            headers={"Retry-After": str(retry_after)},
        )
    q.append(now)


def _enforce_auth_rate_limit(request: Request, action: str, email: str) -> str:
    ip = _client_ip(request)
    email_key = f"{action}:{ip}:{normalize_email(email)}"
    ip_key = f"{action}:{ip}"
    _check_rate_limit(email_key, AUTH_MAX_PER_EMAIL_IP)
    _check_rate_limit(ip_key, AUTH_MAX_PER_IP)
    return email_key


def _send_reset_email(to_email: str, reset_url: str) -> bool:
    """Send password reset email if SMTP_HOST is configured; returns True if emailed."""
    host = os.environ.get("SMTP_HOST", "").strip()
    if not host:
        return False
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    sender = os.environ.get("SMTP_FROM", user or "no-reply@sakhisahay.local").strip()

    msg = EmailMessage()
    msg["Subject"] = "Reset your SakhiSahay password"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        "We received a request to reset your SakhiSahay password.\n\n"
        f"Open this link within 15 minutes to set a new password:\n{reset_url}\n\n"
        "If you did not request this, you can safely ignore this email."
    )
    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.starttls()
            if user and password:
                smtp.login(user, password)
            smtp.send_message(msg)
        return True
    except Exception:  # noqa: BLE001
        log.warning("SMTP password reset delivery failed", exc_info=True)
        return False


class SignUpRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=8, max_length=128)
    display_name: str = Field(default="Friend", min_length=1, max_length=80)


class LogInRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ForgotPasswordResponse(BaseModel):
    message: str
    delivery: str  # "email" | "log"


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    new_password: SecretStr = Field(min_length=8, max_length=128)


class SessionStatus(BaseModel):
    mode: str = "session"
    authenticated: bool = False
    account_id: str | None = None
    display_name: str | None = None
    email: str | None = None


def _is_https(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto.split(",")[0].strip().lower() == "https"


def _set_session_cookie(request: Request, response: Response, token: str) -> None:
    secure = _is_https(request)
    name = COOKIE if secure else LOCAL_COOKIE
    response.set_cookie(
        name,
        token,
        max_age=SESSION_SECONDS,
        secure=secure,
        httponly=True,
        samesite="lax" if not secure else "strict",
        path="/",
    )


def _clear_session_cookies(request: Request, response: Response) -> None:
    secure = _is_https(request)
    for name in (COOKIE, LOCAL_COOKIE):
        response.delete_cookie(
            name,
            secure=secure if name == COOKIE else False,
            httponly=True,
            samesite="lax" if not secure else "strict",
            path="/",
        )


def _status_for(user) -> SessionStatus:
    if user is None:
        return SessionStatus(mode="session", authenticated=False, account_id=None, display_name=None, email=None)
    return SessionStatus(
        mode="session",
        authenticated=True,
        account_id=user.id,
        display_name=user.display_name,
        email=user.email,
    )


@router.get("/session", response_model=SessionStatus)
def current_session(request: Request, db: DbSession) -> SessionStatus:
    user = session_user(db, extract_session_token(request))
    return _status_for(user)


@router.post("/signup", response_model=SessionStatus, status_code=status.HTTP_201_CREATED)
def signup(payload: SignUpRequest, request: Request, response: Response, db: DbSession) -> SessionStatus:
    _enforce_auth_rate_limit(request, "signup", payload.email)
    try:
        user, token = register_account(
            db,
            email=payload.email,
            password=payload.password.get_secret_value(),
            display_name=payload.display_name,
            old_token=extract_session_token(request),
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    _set_session_cookie(request, response, token)
    return _status_for(user)


@router.post("/login", response_model=SessionStatus)
def login(payload: LogInRequest, request: Request, response: Response, db: DbSession) -> SessionStatus:
    email_key = _enforce_auth_rate_limit(request, "login", payload.email)
    result = authenticate_account(
        db,
        email=payload.email,
        password=payload.password.get_secret_value(),
        old_token=extract_session_token(request),
    )
    if result is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    _attempts.pop(email_key, None)
    user, token = result
    _set_session_cookie(request, response, token)
    return _status_for(user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    settings: AppSettings,
    db: DbSession,
) -> ForgotPasswordResponse:
    """Issue a 15-minute single-use password reset link without revealing whether the email exists."""
    _enforce_auth_rate_limit(request, "forgot", payload.email)
    created = create_password_reset(db, payload.email)
    delivery = "email" if os.environ.get("SMTP_HOST", "").strip() else "log"
    if created is not None:
        user, raw_token = created
        origin = settings.auth_origin or f"{request.url.scheme}://{request.url.netloc}"
        reset_url = f"{origin.rstrip('/')}/reset-password?token={raw_token}"
        sent = _send_reset_email(user.email or payload.email, reset_url)
        if not sent:
            delivery = "log"
            # Logged on the server console so local/laptop-hosted demos can copy the reset link without an SMTP account.
            log.info("password reset link generated (expires in 15m): %s", reset_url)
    return ForgotPasswordResponse(
        message="If an account exists for that email, a password reset link has been generated (valid for 15 minutes).",
        delivery=delivery,
    )


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: DbSession) -> dict[str, str]:
    """Complete a password reset using a valid single-use token and revoke all active sessions."""
    _enforce_auth_rate_limit(request, "reset", "token")
    try:
        complete_password_reset(db, token=payload.token.strip(), new_password=payload.new_password.get_secret_value())
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "password_reset"}


@router.post("/change-password")
def update_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    db: DbSession,
    user: CurrentUser,
) -> dict[str, str]:
    """Change password for the currently signed-in account and revoke all other sessions."""
    try:
        token = change_password(
            db,
            user=user,
            current_password=payload.current_password.get_secret_value(),
            new_password=payload.new_password.get_secret_value(),
            old_token=extract_session_token(request),
        )
    except PermissionError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    _set_session_cookie(request, response, token)
    return {"status": "password_updated"}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
@router.post("/sign-out", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, db: DbSession) -> Response:
    end_session(db, extract_session_token(request))
    db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_session_cookies(request, response)
    return response
