from __future__ import annotations

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import models  # noqa: F401  (registers tables on Base.metadata)
from app.db.session import Base, get_engine, get_sessionmaker

LOCAL_USER_ID = "local-default-user-0000000000000"


def init_db() -> None:
    """Create tables and apply safe additive schema upgrades for existing SQLite databases.

    Legacy local-user seeding runs only in test mode when AUTH_MODE=local so
    anonymous visitors in development/production never inherit a shared account.
    """
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    _ensure_additive_columns(engine)
    settings = get_settings()
    if settings.app_env == "test" and settings.auth_mode == "local":
        with get_sessionmaker()() as session:
            ensure_local_user(session)


def _ensure_additive_columns(engine) -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "users" in tables:
        cols = {c["name"] for c in inspector.get_columns("users")}
        with engine.begin() as conn:
            if "planning_pregnancy" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN planning_pregnancy BOOLEAN DEFAULT 0 NOT NULL"))
            if "email" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(254)"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)"))
            if "password_hash" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(256)"))
    # Allow existing SQLite account_sessions tables with NOT NULL access_key_digest to store password sessions cleanly.
    if "account_sessions" in tables and str(engine.url).startswith("sqlite"):
        col_info = {c["name"]: c for c in inspector.get_columns("account_sessions")}
        ak = col_info.get("access_key_digest")
        if ak is not None and not ak.get("nullable", True):
            with engine.begin() as conn:
                conn.execute(text(
                    "CREATE TABLE account_sessions_new ("
                    "digest VARCHAR(64) PRIMARY KEY, "
                    "user_id VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
                    "access_key_digest VARCHAR(64), "
                    "expires_at INTEGER NOT NULL)"
                ))
                conn.execute(text(
                    "INSERT INTO account_sessions_new (digest, user_id, access_key_digest, expires_at) "
                    "SELECT digest, user_id, access_key_digest, expires_at FROM account_sessions"
                ))
                conn.execute(text("DROP TABLE account_sessions"))
                conn.execute(text("ALTER TABLE account_sessions_new RENAME TO account_sessions"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_account_sessions_user_id ON account_sessions (user_id)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_account_sessions_expires_at ON account_sessions (expires_at)"))


def ensure_local_user(session: Session) -> models.User:
    user = session.scalar(select(models.User).where(models.User.id == LOCAL_USER_ID))
    if user is None:
        user = models.User(id=LOCAL_USER_ID, display_name="Friend", preferred_language="en")
        session.add(user)
        session.commit()
    return user
