"""Create or rotate provisioned accounts with `python -m app.accounts`."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import secrets
import time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.init_db import init_db
from app.db.models import AccessKey, AccountSession, User
from app.db.session import get_sessionmaker

COOKIE = "__Host-sakhisahay-session"
SESSION_SECONDS = 8 * 60 * 60
KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def provision(db: Session, *, name: str = "Friend", rotate: str | None = None) -> tuple[str, str]:
    raw_key = secrets.token_urlsafe(32)
    if rotate:
        key = db.get(AccessKey, rotate)
        if key is None:
            raise ValueError("No provisioned account has that ID.")
        key.digest = digest(raw_key)
        db.execute(delete(AccountSession).where(AccountSession.user_id == key.user_id))
    else:
        user = User(display_name=name)
        db.add(user)
        db.flush()
        key = AccessKey(user_id=user.id, digest=digest(raw_key))
        db.add(key)
    db.commit()
    return key.user_id, raw_key


def ensure_key(db: Session, raw_key: str, name: str = "Demo") -> str:
    """Create the account for a known access key if it does not exist yet (idempotent). Returns the account ID."""
    if not KEY_PATTERN.fullmatch(raw_key):
        raise ValueError("The access key must be 43 URL-safe characters: python -c \"import secrets; print(secrets.token_urlsafe(32))\"")
    existing = db.scalar(select(AccessKey).where(AccessKey.digest == digest(raw_key)))
    if existing is not None:
        return existing.user_id
    user = User(display_name=name)
    db.add(user)
    db.flush()
    db.add(AccessKey(user_id=user.id, digest=digest(raw_key)))
    db.commit()
    return user.id


def start_session(db: Session, access_key: str, old_token: str | None) -> str | None:
    if not KEY_PATTERN.fullmatch(access_key):
        return None
    key = db.scalar(select(AccessKey).where(AccessKey.digest == digest(access_key)))
    if key is None:
        return None
    end_session(db, old_token)
    now = int(time.time())
    db.execute(delete(AccountSession).where(AccountSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(AccountSession(digest=digest(token), user_id=key.user_id, access_key_digest=key.digest, expires_at=now + SESSION_SECONDS))
    db.commit()
    return token


def session_user(db: Session, token: str | None) -> User | None:
    if token is None or not KEY_PATTERN.fullmatch(token):
        return None
    return db.scalar(
        select(User)
        .join(AccountSession, AccountSession.user_id == User.id)
        .join(AccessKey, AccessKey.user_id == User.id)
        .where(
            AccountSession.digest == digest(token),
            AccountSession.expires_at > int(time.time()),
            AccountSession.access_key_digest == AccessKey.digest,
        )
    )


def end_session(db: Session, token: str | None) -> None:
    if token and KEY_PATTERN.fullmatch(token):
        db.execute(delete(AccountSession).where(AccountSession.digest == digest(token)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--create", metavar="DISPLAY_NAME")
    commands.add_argument("--rotate", metavar="ACCOUNT_ID")
    commands.add_argument(
        "--ensure-from-env",
        action="store_true",
        help="hosted start-up: create the account for SAKHISAHAY_ACCESS_KEY if missing (name from SAKHISAHAY_ACCOUNT_NAME)",
    )
    args = parser.parse_args()
    if get_settings().auth_mode != "session":
        parser.error("Set AUTH_MODE=session and select the intended database first.")
    if args.ensure_from_env:
        raw = os.environ.get("SAKHISAHAY_ACCESS_KEY", "").strip()
        if not raw:
            print("SAKHISAHAY_ACCESS_KEY is not set; no account created. Sign-in will fail until one is provisioned.")
            return
        init_db()
        with get_sessionmaker()() as db:
            try:
                user_id = ensure_key(db, raw, os.environ.get("SAKHISAHAY_ACCOUNT_NAME", "Demo").strip()[:80] or "Demo")
            except ValueError as exc:
                parser.error(str(exc))
        print(f"Account ready: {user_id}")
        return
    if args.create is not None and not 1 <= len(args.create.strip()) <= 80:
        parser.error("Display name must have 1–80 characters.")
    init_db()
    with get_sessionmaker()() as db:
        try:
            user_id, key = provision(db, name=(args.create or "").strip(), rotate=args.rotate)
        except ValueError as exc:
            parser.error(str(exc))
    print(f"Account ID: {user_id}\nAccess key (shown once): {key}")


if __name__ == "__main__":
    main()
