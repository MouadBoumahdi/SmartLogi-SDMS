"""Unit tests for app/core/security.py: password hashing and JWT tokens."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.exceptions import UnauthorizedException
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


# --- Password hashing (Argon2) ---


def test_hash_password_does_not_keep_plain_text():
    hashed = hash_password("MotDePasse123")

    assert hashed != "MotDePasse123"
    assert hashed.startswith("$argon2id$")


def test_same_password_gives_different_hashes():
    assert hash_password("MotDePasse123") != hash_password("MotDePasse123")


def test_verify_password_accepts_correct_password():
    hashed = hash_password("MotDePasse123")

    assert verify_password("MotDePasse123", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("MotDePasse123")

    assert verify_password("MauvaisMotDePasse", hashed) is False


# --- JWT access token ---


def test_valid_token_returns_payload():
    token = create_access_token(5, "GESTIONNAIRE")

    payload = decode_access_token(token)

    assert payload["sub"] == "5"
    assert payload["role"] == "GESTIONNAIRE"


def test_expired_token_raises_401():
    token = create_access_token(5, "GESTIONNAIRE", expires_delta=timedelta(minutes=-1))

    with pytest.raises(UnauthorizedException) as error:
        decode_access_token(token)

    assert error.value.status_code == 401
    assert error.value.message == "Token expiré, reconnectez-vous."


def test_forged_token_raises_401():
    payload = {
        "sub": "5",
        "role": "GESTIONNAIRE",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    forged_token = jwt.encode(payload, "une-fausse-cle-secrete-de-pirate-32oct", algorithm="HS256")

    with pytest.raises(UnauthorizedException) as error:
        decode_access_token(forged_token)

    assert error.value.status_code == 401
    assert error.value.message == "Token invalide."