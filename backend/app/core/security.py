"""Password hashing and JWT issuing/decoding.

One long-lived access token (24h), no refresh rotation — cut for MVP, see
`FUTURE_SCOPE.md`. `decode_token_from_query` exists for Phase 5's SSE routes:
`EventSource` cannot send an `Authorization` header, so those authenticate via
`?token=` instead.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import get_settings
from app.core.exceptions import InvalidCredentialsError

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plaintext password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: uuid.UUID) -> str:
    """Issue a JWT access token carrying the user id as `sub`, valid for `jwt_expire_hours`."""
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)
    payload = {"sub": str(user_id), "exp": expires_at}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> uuid.UUID:
    """Decode a JWT access token and return the user id it carries.

    Raises `InvalidCredentialsError` on any malformed, unsigned, or expired token.
    """
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return uuid.UUID(payload["sub"])
    except (JWTError, KeyError, ValueError) as exc:
        raise InvalidCredentialsError("Your session has expired. Please log in again.") from exc


def decode_token_from_query(token: str | None) -> uuid.UUID:
    """Decode a JWT passed as a query-string `?token=` value, for SSE routes."""
    if not token:
        raise InvalidCredentialsError("Missing authentication token.")
    return decode_token(token)
