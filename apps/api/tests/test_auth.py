"""Authentication regressions for PR #25, using isolated databases and real sessions."""

import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from scenariominer import auth, main
from scenariominer.db import Base
from scenariominer.models import AuthSession, AuthUser
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

ROLES = ("admin", "engineer", "reviewer")


@pytest.fixture
def passwords(monkeypatch):
    values = {role: secrets.token_urlsafe(24) for role in ROLES}
    for role, password in values.items():
        monkeypatch.setenv(f"AUTH_{role.upper()}_PASSWORD", password)
    return values


@pytest.fixture
def auth_db(tmp_path, monkeypatch, passwords):
    engine = create_engine(f"sqlite:///{(tmp_path / 'auth.db').as_posix()}", connect_args={"timeout": 20})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(auth, "SessionLocal", factory)
    monkeypatch.setattr(main, "SessionLocal", factory)
    monkeypatch.setattr(main, "ensure_schema", lambda: Base.metadata.create_all(engine))
    monkeypatch.setattr(main, "STORAGE_ROOT", tmp_path / "artifacts")
    monkeypatch.setattr(main, "DEMO_AUTH", False)
    monkeypatch.setattr(main, "AUTH_COOKIE_SECURE", True)
    yield factory
    engine.dispose()


@pytest.fixture
def auth_client(auth_db):
    with TestClient(main.app, base_url="https://testserver") as client:
        yield client


def _login(client, passwords, role="engineer"):
    response = client.post("/api/v1/auth/login", json={"username": role, "password": passwords[role]})
    assert response.status_code == 200
    return response, client.cookies[auth.SESSION_COOKIE_NAME]


def test_password_hashes_are_salted_and_verified():
    password = secrets.token_urlsafe(24) + "-mật-khẩu"
    first, second = auth.hash_password(password), auth.hash_password(password)
    assert first != second and password not in first
    assert auth.verify_password(password, first)
    assert not auth.verify_password(password + "wrong", first)


@pytest.mark.parametrize("encoded", ["", "invalid", "scrypt$bad$8$1$salt$digest", "sha256$1$1$1$salt$digest"])
def test_malformed_password_hash_is_rejected(encoded):
    assert not auth.verify_password("not-a-real-password", encoded)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("value", [None, "too-short"])
def test_bootstrap_requires_all_passwords(auth_db, monkeypatch, role, value):
    key = f"AUTH_{role.upper()}_PASSWORD"
    if value is None:
        monkeypatch.delenv(key)
    else:
        monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError, match="at least 12 characters"):
        auth.bootstrap_accounts()
    with auth_db() as db:
        assert db.scalars(select(AuthUser)).all() == []


def test_bootstrap_is_idempotent_and_keeps_sessions(auth_db, passwords):
    auth.bootstrap_accounts()
    with auth_db() as db:
        users = db.scalars(select(AuthUser)).all()
        before = {u.username: (u.id, u.password_hash, u.created_at) for u in users}
        assert {u.role for u in users} == set(ROLES)
        assert all(u.is_active and auth.verify_password(passwords[u.username], u.password_hash) for u in users)
        token = auth.create_session(db, next(u for u in users if u.role == "engineer"))
    auth.bootstrap_accounts()
    with auth_db() as db:
        assert {u.username: (u.id, u.password_hash, u.created_at) for u in db.scalars(select(AuthUser))} == before
        assert db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(token))).revoked_at is None


@pytest.mark.parametrize("existing", [False, True])
def test_bootstrap_is_safe_for_concurrent_startups(auth_db, passwords, monkeypatch, existing):
    if existing:
        auth.bootstrap_accounts()
    with auth_db() as db:
        before = {u.username: (u.id, u.password_hash) for u in db.scalars(select(AuthUser))}
    workers = 4
    barrier = Barrier(workers)
    original_hash = auth.hash_password

    def concurrent_hash(password):
        encoded = original_hash(password)
        if password == passwords["admin"]:
            # Force every startup to reach the first insert together; no timing-based sleeps.
            barrier.wait(timeout=15)
        return encoded

    monkeypatch.setattr(auth, "hash_password", concurrent_hash)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(auth.bootstrap_accounts) for _ in range(workers)]
        for future in futures:
            future.result(timeout=30)
    with auth_db() as db:
        users = db.scalars(select(AuthUser)).all()
        assert len(users) == len(ROLES)
        assert {u.username for u in users} == set(ROLES)
        if existing:
            assert {u.username: (u.id, u.password_hash) for u in users} == before


def test_bootstrap_rotates_only_changed_accounts_sessions(auth_db, passwords, monkeypatch):
    auth.bootstrap_accounts()
    with auth_db() as db:
        users = {u.username: u for u in db.scalars(select(AuthUser))}
        before = {name: (u.id, u.password_hash) for name, u in users.items()}
        tokens = {name: auth.create_session(db, user) for name, user in users.items()}
        old_token = auth.create_session(db, users["engineer"])
        revoked_before = datetime.now(UTC) - timedelta(hours=1)
        db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(old_token))).revoked_at = revoked_before
        db.commit()
    new_password = secrets.token_urlsafe(24)
    monkeypatch.setenv("AUTH_ENGINEER_PASSWORD", new_password)
    auth.bootstrap_accounts()
    with auth_db() as db:
        for user in db.scalars(select(AuthUser)):
            assert user.id == before[user.username][0]
            session = db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(tokens[user.username])))
            if user.role == "engineer":
                assert user.password_hash != before[user.username][1]
                assert auth.verify_password(new_password, user.password_hash)
                assert not auth.verify_password(passwords["engineer"], user.password_hash)
                assert session.revoked_at is not None
            else:
                assert user.password_hash == before[user.username][1]
                assert session.revoked_at is None
        old_session = db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(old_token)))
        assert old_session.revoked_at.replace(tzinfo=UTC) == revoked_before


def test_bootstrap_rolls_back_password_and_session_changes_together(auth_db, passwords, monkeypatch):
    auth.bootstrap_accounts()
    with auth_db() as db:
        engineer = db.scalar(select(AuthUser).where(AuthUser.username == "engineer"))
        old_hash = engineer.password_hash
        token = auth.create_session(db, engineer)
    monkeypatch.setenv("AUTH_ENGINEER_PASSWORD", secrets.token_urlsafe(24))
    original_verify = auth.verify_password

    def fail_on_reviewer(password, encoded):
        if password == passwords["reviewer"]:
            raise RuntimeError("simulated bootstrap failure")
        return original_verify(password, encoded)

    monkeypatch.setattr(auth, "verify_password", fail_on_reviewer)
    with pytest.raises(RuntimeError, match="simulated bootstrap failure"):
        auth.bootstrap_accounts()
    with auth_db() as db:
        assert db.scalar(select(AuthUser).where(AuthUser.username == "engineer")).password_hash == old_hash
        assert db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(token))).revoked_at is None


@pytest.mark.parametrize("role", ROLES)
def test_login_and_me_use_secure_cookie_and_hashed_session(auth_client, auth_db, passwords, role):
    response, token = _login(auth_client, passwords, role)
    user = response.json()["user"]
    assert set(user) == {"id", "username", "name", "role"}
    assert user["username"] == user["role"] == role
    assert passwords[role] not in response.text and token not in response.text
    cookie = response.headers["set-cookie"]
    assert all(value in cookie for value in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"))
    assert f"Max-Age={main.AUTH_SESSION_HOURS * 3600}" in cookie
    assert auth_client.get("/api/v1/auth/me").json() == user
    with auth_db() as db:
        session = db.scalars(select(AuthSession)).one()
        assert session.user_id == user["id"]
        assert session.token_hash == auth.token_digest(token) and session.token_hash != token
        lifetime = (session.expires_at - session.created_at).total_seconds()
        assert lifetime == pytest.approx(main.AUTH_SESSION_HOURS * 3600, abs=1)


@pytest.mark.parametrize("case", ["unknown_user", "wrong_password", "inactive_user"])
def test_login_failure_does_not_disclose_account_or_create_session(auth_client, auth_db, passwords, case):
    if case == "inactive_user":
        with auth_db() as db:
            db.scalar(select(AuthUser).where(AuthUser.username == "engineer")).is_active = False
            db.commit()
    response = auth_client.post("/api/v1/auth/login", json={
        "username": "missing" if case == "unknown_user" else "engineer",
        "password": secrets.token_urlsafe(24) if case == "wrong_password" else passwords["engineer"],
    })
    assert response.status_code == 401
    assert response.json()["detail"] == {"code": "UNAUTHORIZED", "message": "Tên đăng nhập hoặc mật khẩu không đúng."}
    with auth_db() as db:
        assert db.scalars(select(AuthSession)).all() == []


@pytest.mark.parametrize("state", ["expired", "revoked", "inactive"])
def test_invalidated_session_cannot_authenticate(auth_client, auth_db, passwords, state):
    _, token = _login(auth_client, passwords)
    with auth_db() as db:
        session = db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(token)))
        if state == "expired":
            session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        elif state == "revoked":
            session.revoked_at = datetime.now(UTC)
        else:
            db.get(AuthUser, session.user_id).is_active = False
        db.commit()
    assert auth_client.get("/api/v1/auth/me").status_code == 401
    assert auth_client.post("/api/v1/auth/logout").status_code == 401


@pytest.mark.parametrize("enabled", [False, True])
def test_demo_tokens_require_explicit_opt_in(auth_client, monkeypatch, enabled):
    monkeypatch.setattr(main, "DEMO_AUTH", enabled)
    response = auth_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer demo-engineer"})
    assert response.status_code == (200 if enabled else 401)


@pytest.mark.parametrize("cookie", [None, "invalid-session"])
def test_logout_requires_authentication(auth_client, cookie):
    if cookie:
        auth_client.cookies.set(auth.SESSION_COOKIE_NAME, cookie)
    response = auth_client.post("/api/v1/auth/logout")
    assert response.status_code == 401


def test_logout_revokes_only_current_cookie_session(auth_client, auth_db, passwords):
    _, other_token = _login(auth_client, passwords)
    _, current_token = _login(auth_client, passwords)
    response = auth_client.post("/api/v1/auth/logout")
    assert response.status_code == 200 and response.json() == {"ok": True}
    assert auth.SESSION_COOKIE_NAME not in auth_client.cookies
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert auth_client.get("/api/v1/auth/me").status_code == 401
    with auth_db() as db:
        current = db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(current_token)))
        other = db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(other_token)))
        assert current.revoked_at is not None and other.revoked_at is None


@pytest.mark.parametrize("with_other_cookie", [False, True])
def test_logout_revokes_authenticated_bearer_not_other_accounts_cookie(auth_client, auth_db, passwords, with_other_cookie):
    _, token = _login(auth_client, passwords, "engineer")
    auth_client.cookies.clear()
    other_token = None
    if with_other_cookie:
        _, other_token = _login(auth_client, passwords, "reviewer")
    headers = {"Authorization": f"Bearer {token}"}
    assert auth_client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert auth_client.get("/api/v1/auth/me", headers=headers).status_code == 401
    with auth_db() as db:
        assert db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(token))).revoked_at is not None
        if other_token:
            assert db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(other_token))).revoked_at is None


def test_logout_does_not_fall_back_to_cookie_for_invalid_bearer(auth_client, auth_db, passwords):
    _, token = _login(auth_client, passwords)
    response = auth_client.post("/api/v1/auth/logout", headers={"Authorization": "Bearer invalid-session"})
    assert response.status_code == 401
    with auth_db() as db:
        assert db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(token))).revoked_at is None


def test_logout_checks_session_owner(auth_client, auth_db, passwords, monkeypatch):
    _, token = _login(auth_client, passwords, "reviewer")
    with auth_db() as db:
        engineer = auth.public_user(db.scalar(select(AuthUser).where(AuthUser.username == "engineer")))
    # Verify the ownership guard independently of which credential the dependency selected.
    monkeypatch.setitem(main.app.dependency_overrides, main.current_user, lambda: engineer)
    assert auth_client.post("/api/v1/auth/logout").status_code == 200
    with auth_db() as db:
        assert db.scalar(select(AuthSession).where(AuthSession.token_hash == auth.token_digest(token))).revoked_at is None


@pytest.mark.parametrize("role,run_status,review_status", [
    ("admin", 202, 409), ("engineer", 202, 403), ("reviewer", 403, 409),
])
def test_real_sessions_enforce_backend_write_roles(auth_client, passwords, monkeypatch, role, run_status, review_status):
    _login(auth_client, passwords, role)
    monkeypatch.setattr(main.process_run, "delay", lambda _: SimpleNamespace(id="test-job"))
    response = auth_client.post("/api/v1/runs", json={
        "name": "Auth test", "dataset": "av2_val", "event_types": ["cut_in"],
    })
    assert response.status_code == run_status
    # Authorized reviewers reach state validation (409); engineers are stopped by RBAC (403).
    response = auth_client.post("/api/v1/scenarios/missing/review", json={"decision": "approve"})
    assert response.status_code == review_status
