"""Individual user accounts (email + password) and server-side session management.

Also includes a CLI command (`python -m app.accounts --claim-legacy`) so the
legitimate owner of a pre-migration local-demo account can attach an email and
password to their preserved records without exposing them to other users.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import re
import secrets
import time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.init_db import LOCAL_USER_ID, init_db
from app.db.models import AccessKey, AccountSession, PasswordResetToken, User
from app.db.session import get_sessionmaker

COOKIE = "__Host-sakhisahay-session"
LOCAL_COOKIE = "sakhisahay-session"
SESSION_SECONDS = 7 * 24 * 60 * 60
RESET_TOKEN_SECONDS = 15 * 60
KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LEN = 8


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        return False
    parts = stored.split("$")
    if len(parts) != 3:
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=len(expected))
    return hmac.compare_digest(derived, expected)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _create_session(db: Session, user_id: str, old_token: str | None = None, access_key_digest: str | None = None) -> str:
    end_session(db, old_token)
    now = int(time.time())
    db.execute(delete(AccountSession).where(AccountSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(
        AccountSession(
            digest=digest(token),
            user_id=user_id,
            access_key_digest=access_key_digest,
            expires_at=now + SESSION_SECONDS,
        )
    )
    db.commit()
    return token


def register_account(
    db: Session,
    *,
    email: str,
    password: str,
    display_name: str = "Friend",
    old_token: str | None = None,
) -> tuple[User, str]:
    clean_email = normalize_email(email)
    if not EMAIL_PATTERN.fullmatch(clean_email):
        raise ValueError("Please enter a valid email address.")
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    existing = db.scalar(select(User).where(User.email == clean_email))
    if existing is not None:
        raise ValueError("An account with this email already exists.")
    name = (display_name or "Friend").strip()[:80] or "Friend"
    user = User(email=clean_email, password_hash=hash_password(password), display_name=name)
    db.add(user)
    db.flush()
    token = _create_session(db, user.id, old_token=old_token)
    db.refresh(user)
    return user, token


def authenticate_account(
    db: Session,
    *,
    email: str,
    password: str,
    old_token: str | None = None,
) -> tuple[User, str] | None:
    clean_email = normalize_email(email)
    user = db.scalar(select(User).where(User.email == clean_email))
    if user is None or not verify_password(password, user.password_hash):
        return None
    token = _create_session(db, user.id, old_token=old_token)
    return user, token


def claim_legacy_account(db: Session, *, user_id: str, email: str, password: str, display_name: str | None = None) -> User:
    """Attach email + password credentials to an existing preserved account (e.g. legacy local user)."""
    clean_email = normalize_email(email)
    if not EMAIL_PATTERN.fullmatch(clean_email):
        raise ValueError("Please enter a valid email address.")
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    user = db.get(User, user_id)
    if user is None:
        raise ValueError(f"No account found with ID '{user_id}'.")
    other = db.scalar(select(User).where(User.email == clean_email, User.id != user_id))
    if other is not None:
        raise ValueError("Another account already uses this email address.")
    user.email = clean_email
    user.password_hash = hash_password(password)
    if display_name and display_name.strip():
        user.display_name = display_name.strip()[:80]
    db.commit()
    db.refresh(user)
    return user


def session_user(db: Session, token: str | None) -> User | None:
    if token is None or not KEY_PATTERN.fullmatch(token):
        return None
    sess = db.scalar(
        select(AccountSession).where(
            AccountSession.digest == digest(token),
            AccountSession.expires_at > int(time.time()),
        )
    )
    if sess is None:
        return None
    # If this session came from a legacy access key, verify the key was not rotated.
    if sess.access_key_digest is not None:
        key = db.get(AccessKey, sess.user_id)
        if key is None or key.digest != sess.access_key_digest:
            return None
    return db.get(User, sess.user_id)


def end_session(db: Session, token: str | None) -> None:
    if token and KEY_PATTERN.fullmatch(token):
        db.execute(delete(AccountSession).where(AccountSession.digest == digest(token)))


def change_password(
    db: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
    old_token: str | None = None,
) -> str:
    """Verify current password, update hash, revoke all existing sessions, and issue a fresh session token."""
    if not verify_password(current_password, user.password_hash):
        raise PermissionError("Current password is incorrect.")
    if len(new_password) < MIN_PASSWORD_LEN:
        raise ValueError(f"New password must be at least {MIN_PASSWORD_LEN} characters.")
    if current_password == new_password:
        raise ValueError("New password must be different from your current password.")
    user.password_hash = hash_password(new_password)
    # Revoke every active session for this account so stolen sessions cannot persist after password change.
    db.execute(delete(AccountSession).where(AccountSession.user_id == user.id))
    db.flush()
    return _create_session(db, user.id, old_token=old_token)


def create_password_reset(db: Session, email: str) -> tuple[User, str] | None:
    """Create a single-use 15-minute password reset token if an account exists for email."""
    clean = normalize_email(email)
    user = db.scalar(select(User).where(User.email == clean))
    if user is None:
        return None
    now = int(time.time())
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.expires_at <= now))
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            digest=digest(raw_token),
            user_id=user.id,
            expires_at=now + RESET_TOKEN_SECONDS,
            used=False,
        )
    )
    db.commit()
    return user, raw_token


def complete_password_reset(db: Session, *, token: str, new_password: str) -> User:
    """Verify a reset token, update the password, mark token used, and revoke all existing sessions."""
    if not KEY_PATTERN.fullmatch(token):
        raise ValueError("This password reset link is invalid or has expired.")
    if len(new_password) < MIN_PASSWORD_LEN:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    now = int(time.time())
    row = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.digest == digest(token),
            PasswordResetToken.used.is_(False),
            PasswordResetToken.expires_at > now,
        )
    )
    if row is None:
        raise ValueError("This password reset link is invalid or has expired.")
    user = db.get(User, row.user_id)
    if user is None:
        raise ValueError("This password reset link is invalid or has expired.")
    user.password_hash = hash_password(new_password)
    row.used = True
    db.execute(delete(AccountSession).where(AccountSession.user_id == user.id))
    db.commit()
    db.refresh(user)
    return user


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim-legacy", action="store_true", help="Attach email & password to a preserved account.")
    parser.add_argument("--user-id", default=LOCAL_USER_ID, help="Account ID to claim (default: legacy local user).")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default="")
    args = parser.parse_args()
    init_db()
    with get_sessionmaker()() as db:
        if args.claim_legacy:
            user = claim_legacy_account(
                db, user_id=args.user_id, email=args.email, password=args.password, display_name=args.name or None
            )
            print(f"Claimed preserved account {user.id} for {user.email}")
        else:
            user, _ = register_account(db, email=args.email, password=args.password, display_name=args.name or "Friend")
            print(f"Created account {user.id} for {user.email}")


if __name__ == "__main__":
    main()
