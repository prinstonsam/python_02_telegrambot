import time

import pytest

from app.core.exceptions import InvalidTokenError, TokenExpiredError
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_hash_password_is_not_plain():
    h = hash_password("supersecret")
    assert h != "supersecret"
    assert verify_password("supersecret", h)
    assert not verify_password("wrong", h)


def test_create_and_decode_access_token():
    token = create_access_token(sub="42", role="admin")
    payload = decode_token(token)
    assert payload["sub"] == "42"
    assert payload["role"] == "admin"
    assert "iat" in payload
    assert "exp" in payload
    assert payload["exp"] > payload["iat"]


def test_decode_invalid_token_raises():
    with pytest.raises(InvalidTokenError):
        decode_token("not.a.jwt")


def test_decode_expired_token_raises():
    token = create_access_token(sub="1", role="user", expires_minutes=-1)
    time.sleep(0.1)
    with pytest.raises(TokenExpiredError):
        decode_token(token)
