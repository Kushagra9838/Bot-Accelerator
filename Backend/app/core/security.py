import secrets
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def session_version(password_changed_at: datetime) -> int:
    """Microseconds since the epoch, exactly. Tokens carry it and must match the account's current
    value, so changing the password (or deactivating) ends every older session, even one issued in
    the same second (a seconds-precision "issued before" check can't tell those apart)."""
    return (password_changed_at - _EPOCH) // timedelta(microseconds=1)


def create_access_token(subject: str, token_type: str, version: int) -> str:
    """`token_type` is "admin" (super admin) or "tenant" (a tenant user); `version` is session_version()."""
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "type": token_type,
        "sv": version,
        "jti": secrets.token_hex(16),  # unique id so this token can be revoked on logout
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Raises jwt.InvalidTokenError on a bad, expired or tampered token."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "iat", "exp", "jti", "sv"]},
    )


def generate_public_key(prefix: str = "pk") -> str:
    return f"{prefix}_{secrets.token_urlsafe(24)}"
