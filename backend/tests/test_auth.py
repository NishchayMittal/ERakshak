from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from jose import jwt

from app import auth
from app.config import settings


def test_password_strength_and_hashing():
    assert auth.is_strong_password("Password123!") is True
    assert auth.is_strong_password("weak") is False

    hashed = auth.hash_password("Password123!")
    assert auth.verify_password("Password123!", hashed) is True
    assert auth.verify_password("WrongPass1!", hashed) is False


def test_create_and_decode_access_token():
    token = auth.create_access_token("INV-001")
    assert auth.decode_access_token(token) == "INV-001"


def test_decode_expired_token_raises_401():
    expired_payload = {
        "sub": "INV-001",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }
    expired_token = jwt.encode(expired_payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    with pytest.raises(HTTPException) as exc:
        auth.decode_access_token(expired_token)
    assert exc.value.status_code == 401


def test_decode_invalid_or_missing_sub_token_raises_401():
    with pytest.raises(HTTPException) as exc1:
        auth.decode_access_token("not.a.valid.jwt")
    assert exc1.value.status_code == 401

    no_sub_token = jwt.encode({"exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    with pytest.raises(HTTPException) as exc2:
        auth.decode_access_token(no_sub_token)
    assert exc2.value.status_code == 401
