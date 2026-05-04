from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import settings
from app.core.jwt import JWTValidationError, decode_and_validate


def _make_token(sub: str = "1", *, expires_in_min: int = 5) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "role": "user",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_in_min)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG)


def test_decode_valid_token():
    token = _make_token(sub="42")
    payload = decode_and_validate(token)
    assert payload["sub"] == "42"
    assert payload["role"] == "user"


def test_garbage_token_raises():
    with pytest.raises(JWTValidationError):
        decode_and_validate("not-a-jwt-at-all")


def test_expired_token_raises():
    token = _make_token(sub="1", expires_in_min=-1)
    with pytest.raises(JWTValidationError):
        decode_and_validate(token)


def test_wrong_signature_raises():
    payload = {"sub": "1", "role": "user", "iat": 0, "exp": 9999999999}
    bad = jwt.encode(payload, "different_secret", algorithm=settings.JWT_ALG)
    with pytest.raises(JWTValidationError):
        decode_and_validate(bad)
