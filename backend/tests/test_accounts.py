from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.accounts import COOKIE, LOCAL_COOKIE, claim_legacy_account, digest
from app.api.routes_auth import _reset_rate_limits
from app.config import get_settings
from app.db.init_db import LOCAL_USER_ID
from app.db.models import AccountSession, PeriodRecord, User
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


@pytest.fixture(autouse=True)
def _clean_auth_users():
    _reset_rate_limits()
    yield
    _reset_rate_limits()
    with get_sessionmaker()() as db:
        db.query(AccountSession).delete()
        db.query(PeriodRecord).delete()
        db.query(User).filter(User.email.is_not(None)).delete()
        db.commit()


def test_individual_accounts_strict_isolation_anonymous_and_persistence(hosted):
    # 1. Anonymous visitor starts signed out and cannot access personal data
    sess = hosted.get("/api/auth/session")
    assert sess.status_code == 200
    assert sess.json()["authenticated"] is False
    assert sess.json()["account_id"] is None
    assert sess.headers["cache-control"] == "no-store"
    assert hosted.get("/api/tracker/periods").status_code == 401
    assert hosted.get("/api/privacy/export").status_code == 401
    assert hosted.post("/api/summary", json={"months": 6, "include_cycles": True, "include_symptoms": True, "include_mood_symptoms": True, "include_checks": True, "reason": None, "questions": []}).status_code == 401

    # 2. Sign up Account A and add two period logs
    a_res = hosted.post("/api/auth/signup", json={"email": "account.a@example.test", "password": "Password123!", "display_name": "Account A"})
    assert a_res.status_code == 201
    account_a_id = a_res.json()["account_id"]
    assert account_a_id
    assert a_res.json()["authenticated"] is True
    cookie_header = a_res.headers["set-cookie"].lower()
    assert all(token in cookie_header for token in ("secure", "httponly", "samesite=strict", "path=/"))
    token_a = a_res.cookies[COOKIE]

    p1_start = (date.today() - timedelta(days=40)).isoformat()
    p2_start = (date.today() - timedelta(days=10)).isoformat()
    p1 = hosted.post("/api/tracker/periods", json={"start_date": p1_start})
    p2 = hosted.post("/api/tracker/periods", json={"start_date": p2_start})
    assert p1.status_code == 201 and p2.status_code == 201
    p1_id = p1.json()["id"]
    assert len(hosted.get("/api/tracker/periods").json()) == 2
    assert len(hosted.get("/api/privacy/export").json()["periods"]) == 2
    # Cross-origin mutation still blocked
    assert hosted.delete("/api/privacy/all", headers={"Origin": "https://elsewhere.test"}).status_code == 403

    # 3. Sign up Account B: starts empty and cannot read, edit, delete, or export Account A's records
    b_res = hosted.post("/api/auth/signup", json={"email": "account.b@example.test", "password": "Password456!", "display_name": "Account B"})
    assert b_res.status_code == 201
    account_b_id = b_res.json()["account_id"]
    assert account_b_id != account_a_id
    assert hosted.get("/api/tracker/periods").json() == []
    assert hosted.get("/api/privacy/export").json()["periods"] == []
    assert hosted.put(f"/api/tracker/periods/{p1_id}", json={"start_date": p1_start}).status_code == 404
    assert hosted.delete(f"/api/tracker/periods/{p1_id}").status_code == 404
    # Previous session token for A was ended when switching
    with get_sessionmaker()() as db:
        assert db.get(AccountSession, digest(token_a)) is None

    # 4. Log out and continue anonymously: Account A's records are hidden and anonymous actions create no shared records
    assert hosted.post("/api/auth/logout").status_code == 204
    assert hosted.get("/api/auth/session").json()["authenticated"] is False
    assert hosted.get("/api/tracker/periods").status_code == 401
    assert hosted.post("/api/tracker/periods", json={"start_date": date.today().isoformat()}).status_code == 401
    # Public / anonymous endpoints work without login
    assert hosted.get("/api/medicines/jan-aushadhi?q=metformin").status_code == 200
    assert hosted.get("/api/doctors/options?city=Dehradun").status_code == 200
    pcos_anon_payload = {
        "age": 24, "height_cm": 160, "weight_kg": 58, "irregular_cycles": False, "period_days": 5,
        "weight_gain": False, "hair_growth": False, "skin_darkening": False, "hair_loss": False,
        "pimples": False, "fast_food": False, "regular_exercise": True,
        "use_tracker": False, "save_result": False, "language": "en",
    }
    assert hosted.post("/api/pcos/check", json=pcos_anon_payload).status_code == 200
    # Attempting to save anonymously is rejected with 401
    assert hosted.post("/api/pcos/check", json={**pcos_anon_payload, "save_result": True}).status_code == 401

    # 5. Log back in as Account A and verify both period logs persisted
    wrong = hosted.post("/api/auth/login", json={"email": "account.a@example.test", "password": "WrongPassword"})
    assert wrong.status_code == 401
    relogin = hosted.post("/api/auth/login", json={"email": "account.a@example.test", "password": "Password123!"})
    assert relogin.status_code == 200
    assert relogin.json()["account_id"] == account_a_id
    periods = hosted.get("/api/tracker/periods").json()
    assert len(periods) == 2
    assert {p["start_date"] for p in periods} == {p1_start, p2_start}


def test_expired_session_is_rejected(hosted):
    r = hosted.post("/api/auth/signup", json={"email": "expiry@example.test", "password": "Password123!", "display_name": "Expiry"})
    assert r.status_code == 201
    tok = r.cookies.get(COOKIE) or r.cookies.get(LOCAL_COOKIE)
    with get_sessionmaker()() as db:
        session = db.get(AccountSession, digest(tok))
        session.expires_at = 0
        db.commit()
    assert hosted.get("/api/tracker/periods").status_code == 401


def test_legacy_shared_records_stay_private_until_claimed(hosted):
    # Seed a preserved legacy local-default-user record directly in DB
    with get_sessionmaker()() as db:
        legacy = db.get(User, LOCAL_USER_ID)
        if legacy is None:
            legacy = User(id=LOCAL_USER_ID, display_name="Legacy Owner")
            db.add(legacy)
            db.flush()
        db.add(PeriodRecord(user_id=LOCAL_USER_ID, start_date=date.today() - timedelta(days=20)))
        db.commit()

    # Anonymous cannot see it, and a brand-new user cannot see it
    assert hosted.get("/api/tracker/periods").status_code == 401
    assert hosted.post("/api/auth/signup", json={"email": "newuser@example.test", "password": "Password123!"}).status_code == 201
    assert hosted.get("/api/tracker/periods").json() == []
    assert hosted.post("/api/auth/logout").status_code == 204

    # Legitimate owner claims the preserved account via CLI helper and regains access
    with get_sessionmaker()() as db:
        claim_legacy_account(db, user_id=LOCAL_USER_ID, email="owner@example.test", password="OwnerPassword123!", display_name="Owner")
    login = hosted.post("/api/auth/login", json={"email": "owner@example.test", "password": "OwnerPassword123!"})
    assert login.status_code == 200
    assert login.json()["account_id"] == LOCAL_USER_ID
    assert len(hosted.get("/api/tracker/periods").json()) == 1


def test_login_rate_limiting_blocks_brute_force(hosted):
    assert hosted.post("/api/auth/signup", json={"email": "brute@example.test", "password": "Password123!"}).status_code == 201
    assert hosted.post("/api/auth/logout").status_code == 204
    for _ in range(10):
        r = hosted.post("/api/auth/login", json={"email": "brute@example.test", "password": "WrongPass!"})
        assert r.status_code == 401
    blocked = hosted.post("/api/auth/login", json={"email": "brute@example.test", "password": "Password123!"})
    assert blocked.status_code == 429
    assert "retry-after" in {k.lower() for k in blocked.headers}


def test_change_password_updates_credentials_and_revokes_other_sessions(hosted):
    r = hosted.post("/api/auth/signup", json={"email": "pw@example.test", "password": "OldPassword1!", "display_name": "PW"})
    assert r.status_code == 201
    old_tok = r.cookies.get(COOKIE) or r.cookies.get(LOCAL_COOKIE)

    bad = hosted.post("/api/auth/change-password", json={"current_password": "WrongOld1!", "new_password": "NewPassword2!"})
    assert bad.status_code == 401

    ok = hosted.post("/api/auth/change-password", json={"current_password": "OldPassword1!", "new_password": "NewPassword2!"})
    assert ok.status_code == 200
    with get_sessionmaker()() as db:
        assert db.get(AccountSession, digest(old_tok)) is None
    assert hosted.get("/api/auth/session").json()["authenticated"] is True
    assert hosted.post("/api/auth/logout").status_code == 204
    assert hosted.post("/api/auth/login", json={"email": "pw@example.test", "password": "OldPassword1!"}).status_code == 401
    assert hosted.post("/api/auth/login", json={"email": "pw@example.test", "password": "NewPassword2!"}).status_code == 200


def test_forgot_and_reset_password_flow(hosted):
    from app.accounts import create_password_reset

    r = hosted.post("/api/auth/signup", json={"email": "reset@example.test", "password": "OldPassword1!", "display_name": "Reset"})
    assert r.status_code == 201
    unk = hosted.post("/api/auth/forgot-password", json={"email": "nobody@example.test"})
    assert unk.status_code == 200
    known = hosted.post("/api/auth/forgot-password", json={"email": "reset@example.test"})
    assert known.status_code == 200
    with get_sessionmaker()() as db:
        _, raw_token = create_password_reset(db, "reset@example.test")
    ok = hosted.post("/api/auth/reset-password", json={"token": raw_token, "new_password": "BrandNewPassword9!"})
    assert ok.status_code == 200
    reuse = hosted.post("/api/auth/reset-password", json={"token": raw_token, "new_password": "AnotherPassword9!"})
    assert reuse.status_code == 400
    assert hosted.get("/api/tracker/periods").status_code == 401
    assert hosted.post("/api/auth/login", json={"email": "reset@example.test", "password": "OldPassword1!"}).status_code == 401
    assert hosted.post("/api/auth/login", json={"email": "reset@example.test", "password": "BrandNewPassword9!"}).status_code == 200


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
