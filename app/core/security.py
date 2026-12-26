"""Security tools: password hashing (Argon2) and JWT access tokens."""

from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedException

# Argon2 with the parameters recommended by pwdlib.
password_hash = PasswordHash.recommended()


# ---------- passwords ----------

def hash_password(password: str) -> str:
    """Return the Argon2 hash of a password (a random salt is added automatically)."""
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Check a typed password against the stored hash."""
    return password_hash.verify(password, hashed_password)


# ---------- JWT access tokens ----------

def create_access_token(
    user_id: int, role: str, expires_delta: timedelta | None = None
) -> str:
    """Create a signed JWT that contains sub (user id), role and exp."""
    settings = get_settings()
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.now(timezone.utc) + expires_delta,
    }
    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    """Check the token (signature + expiration) and return its payload.

    Raises UnauthorizedException (401) if the token is expired, forged or malformed.
    """
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "role", "exp"]},
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedException("Token expiré, reconnectez-vous.")
    except jwt.InvalidTokenError:
        raise UnauthorizedException("Token invalide.")