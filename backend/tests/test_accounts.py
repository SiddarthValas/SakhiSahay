from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.accounts import COOKIE, digest, provision
from app.config import get_settings
from app.db.models import AccessKey, AccountSession
from app.db.session import get_sessionmaker
from app.main import create_app

ORIGIN = "https://example.test"


@pytest.fixture
def hosted(monkeypatch):
    with monkeypatch.context() as env:
        env.setenv("APP_ENV", "production")
        env.setenv("AUTH_MODE", "session")
        env.setenv("AUTH_ORIGIN", ORIGIN)
        get_settings.cache_clear()
        try:
            with TestClient(create_app(), base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
                yield client
        finally:
            get_settings.cache_clear()


def test_hosted_health_records_require_an_account_and_are_isolated(hosted):
    with get_sessionmaker()() as db:
        first_id, first_key = provision(db, name="Test One")
        second_id, second_key = provision(db, name="Test Two")
        assert db.get(AccessKey, first_id).digest == digest(first_key)

    assert hosted.get("/api/auth/session").json() == {"mode": "session", "account_id": None}
    assert hosted.get("/api/privacy/export").status_code == 401
    assert hosted.post("/api/auth/sign-in", json={"access_key": "invalid"}).status_code == 401

    signed_in = hosted.post("/api/auth/sign-in", json={"access_key": first_key})
    assert signed_in.json()["account_id"] == first_id
    cookie_header = signed_in.headers["set-cookie"].lower()
    assert all(token in cookie_header for token in ("secure", "httponly", "samesite=strict", "path=/"))
    original_token = signed_in.cookies[COOKIE]
    assert hosted.get("/api/auth/session").headers["cache-control"] == "no-store"
    start = (date.today() - timedelta(days=10)).isoformat()
    assert hosted.post("/api/tracker/periods", json={"start_date": start}).status_code == 201
    assert hosted.delete("/api/privacy/all", headers={"Origin": "https://elsewhere.test"}).status_code == 403
    assert len(hosted.get("/api/privacy/export").json()["periods"]) == 1

    assert hosted.post("/api/auth/sign-in", json={"access_key": second_key}).json()["account_id"] == second_id
    assert hosted.get("/api/tracker/periods").json() == []
    assert hosted.post("/api/auth/sign-out").status_code == 204
    assert hosted.get("/api/tracker/periods").status_code == 401
    with get_sessionmaker()() as db:
        assert db.get(AccountSession, digest(original_token)) is None


def test_expired_and_rotated_sessions_are_rejected(hosted):
    with get_sessionmaker()() as db:
        account_id, key = provision(db)
    r = hosted.post("/api/auth/sign-in", json={"access_key": key})
    with get_sessionmaker()() as db:
        session = db.get(AccountSession, digest(r.cookies[COOKIE]))
        session.expires_at = 0
        db.commit()
    assert hosted.get("/api/tracker/periods").status_code == 401

    assert hosted.post("/api/auth/sign-in", json={"access_key": key}).status_code == 200
    with get_sessionmaker()() as db:
        _, new_key = provision(db, rotate=account_id)
    assert hosted.get("/api/tracker/periods").status_code == 401
    assert hosted.post("/api/auth/sign-in", json={"access_key": key}).status_code == 401
    assert hosted.post("/api/auth/sign-in", json={"access_key": new_key}).json()["account_id"] == account_id


def test_hosted_local_mode_fails_at_startup(monkeypatch):
    with monkeypatch.context() as env:
        env.setenv("APP_ENV", "production")
        get_settings.cache_clear()
        try:
            with pytest.raises(RuntimeError, match="AUTH_MODE=session"):
                with TestClient(create_app()):
                    pass
        finally:
            get_settings.cache_clear()


def test_ensure_key_is_idempotent_and_validates():
    import secrets

    import pytest

    from app.accounts import ensure_key, session_user, start_session
    from app.db.session import get_sessionmaker

    key = secrets.token_urlsafe(32)
    with get_sessionmaker()() as db:
        first = ensure_key(db, key, "Panel")
        assert ensure_key(db, key, "Panel") == first
        token = start_session(db, key, None)
        assert session_user(db, token).id == first
        with pytest.raises(ValueError):
            ensure_key(db, "too-short", "Panel")
