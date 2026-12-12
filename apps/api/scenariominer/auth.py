"""Password hashing, bootstrap accounts, and opaque web sessions."""

import base64
import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .config import AUTH_SESSION_HOURS
from .db import SessionLocal
from .models import AuthSession, AuthUser

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_BYTES = 32
_SCRYPT_MAX_MEMORY = 64 * 1024 * 1024
SESSION_COOKIE_NAME = "scenariominer_session"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R,
        p=_SCRYPT_P, dklen=_SCRYPT_BYTES, maxmem=_SCRYPT_MAX_MEMORY,
    )
    return "$".join((
        "scrypt", str(_SCRYPT_N), str(_SCRYPT_R), str(_SCRYPT_P),
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    ))


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt_text, digest_text = encoded.split("$", 5)
        if (algorithm != "scrypt" or int(n) != _SCRYPT_N or int(r) != _SCRYPT_R
                or int(p) != _SCRYPT_P):
            return False
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_text.encode("ascii"))
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R,
            p=_SCRYPT_P, dklen=_SCRYPT_BYTES, maxmem=_SCRYPT_MAX_MEMORY,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def public_user(user: AuthUser) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "name": user.display_name,
        "role": user.role,
    }


def bootstrap_accounts() -> None:
    accounts = (
        ("AUTH_ADMIN_PASSWORD", "admin", "ScenarioMiner Admin", "admin"),
        ("AUTH_ENGINEER_PASSWORD", "engineer", "Kỹ sư kịch bản", "engineer"),
        ("AUTH_REVIEWER_PASSWORD", "reviewer", "Người duyệt", "reviewer"),
    )
    passwords = [(name, username, display_name, role, os.getenv(name, ""))
                 for name, username, display_name, role in accounts]
    if any(not password or len(password) < 12 for _, _, _, _, password in passwords):
        raise RuntimeError(
            "Configure AUTH_ADMIN_PASSWORD, AUTH_ENGINEER_PASSWORD and "
            "AUTH_REVIEWER_PASSWORD (at least 12 characters each)."
        )

    now = datetime.now(UTC)
    with SessionLocal() as db:
        insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgresql_insert
        for _, username, display_name, role, password in passwords:
            encoded = hash_password(password)
            # Row locks alone cannot protect an account that does not exist yet.
            db.execute(insert(AuthUser).values(
                username=username, display_name=display_name, role=role,
                password_hash=encoded, is_active=True,
            ).on_conflict_do_nothing(index_elements=[AuthUser.username]))
            # Serialize password rotation, including session revocation, across API workers.
            user = db.scalars(select(AuthUser).where(AuthUser.username == username).with_for_update()).one()
            user.display_name = display_name
            user.role = role
            user.is_active = True
            if not verify_password(password, user.password_hash):
                user.password_hash = encoded
                db.execute(update(AuthSession).where(
                    AuthSession.user_id == user.id,
                    AuthSession.revoked_at.is_(None),
                ).values(revoked_at=now))
        db.commit()


def create_session(db, user: AuthUser) -> str:
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(
        user_id=user.id,
        token_hash=token_digest(token),
        expires_at=datetime.now(UTC) + timedelta(hours=AUTH_SESSION_HOURS),
    ))
    db.commit()
    return token
